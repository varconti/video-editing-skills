"""Catálogo incremental, privado e somente leitura na origem."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import csv, hashlib, json, math, os, re, shutil, sqlite3, struct, subprocess, sys
import numpy as np

ROOT = Path(os.environ["SFX_ROOT"]).expanduser() if os.getenv("SFX_ROOT") else None
STORE = Path(os.getenv("SFX_STORE") or ".sound-design").expanduser()
SUFFIXES = set(".wav .wave .aiff .aif .aifc .mp3 .flac .ogg .opus .caf .m4a .aac .wma .mp4 .mov .mkv .webm .m4v .bwf".split())
VERSION = 1
FF = shutil.which("ffmpeg") or "ffmpeg"

def lock_file(handle, wait=True):
    """The caller keeps the lock by holding the file open."""
    if os.name == "nt":
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK if wait else msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        flags = fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB
        fcntl.flock(handle, flags)


def signature(path):
    s = path.stat()
    return f"{VERSION}/{s.st_size}/{s.st_mtime_ns}/{s.st_ctime_ns}"

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def enumerate_files(root):
    def fail(err):
        raise err
    media, meta = {}, {}
    for folder, dirs, names in os.walk(root, onerror=fail):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d!='__MACOSX' and not (base/d).is_symlink())
        for name in names:
            p = base / name
            if name.startswith(".") or p.is_symlink() or not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext in SUFFIXES:
                media[str(p)] = signature(p)
            elif ext == '.csv' and 'metadata' in name.lower():
                with p.open(encoding="utf-8-sig", errors="replace", newline="") as f:
                    for row in csv.DictReader(f):
                        key = (p.relative_to(root).parts[0], row.get("Filename"))
                        if key[1]:
                            meta[key] = " ".join(dict.fromkeys((row.get(k) or "")[:500] for k in
                                ("Description", "Keywords", "CategoryFull", "VendorCategory"))).strip()
    if not media:
        raise ValueError("Pasta ausente ou vazia. Índice preservado. Confira o acervo.")
    return media, meta

def parse_header(stream):
    header = stream.read(12)
    if header[:4] != b"RIFF" or header[8:] != b"WAVE":
        raise ValueError("Fluxo de áudio ausente ou ilegível")
    channels = rate = 0
    while True:
        key, n = struct.unpack("<4sI", stream.read(8))
        if key == b"data" and 1 <= channels <= 32 and 1000 <= rate <= 768000:
            return channels, rate
        if n > 2**20:
            raise ValueError("Cabeçalho WAV incompatível")
        block = stream.read(n + n%2)
        if key == b"fmt ":
            _, channels, rate = struct.unpack_from("<HHI", block)

def db(x):
    return round(20*math.log10(max(x,1e-8)),3)

def analyze(path):
    # Keep native sample rate and both channels. Track whole-clip energy and peak.
    cmd=[FF,"-nostdin","-xerror","-v","error","-threads","1","-filter_threads","1",
         "-protocol_whitelist","file,pipe","-i",str(path),"-map","0:a:0","-map_metadata","-1",
         "-vn","-sn","-dn","-c:a","pcm_f32le","-f","wav","pipe:1"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            channels, rate = parse_header(proc.stdout)
            width = 2048 if rate <= 48000 else 4096
            window = np.hanning(width).astype('f')
            power = np.zeros(width//2+1)
            freq = np.fft.rfftfreq(width, 1/rate)
            count=peak_at=0
            energy=peak=0.
            envelopes=[]
            block_size=width*64
            while True:
                raw=proc.stdout.read(block_size*channels*4)
                if not raw: break
                x=np.frombuffer(raw,dtype="<f4").reshape(-1,channels)
                a=np.abs(x)
                loc=int(a.argmax())
                top=float(a.flat[loc])
                if top > peak:
                    peak,peak_at=top, count+loc//channels
                energy+=float(np.sum(x*x,dtype=np.float64))
                # A sub-ms envelope finds the first substantial transient without
                # accumulating rounding at block boundaries.
                mono=a.max(axis=1) if channels>1 else a[:,0]
                pad=(-len(x))%64
                envelopes.append(np.pad(mono,(0,pad)).reshape(-1,64).max(axis=1))
                # Non-overlapping spectra across the entire file; avoid stereo cancellation.
                sig=np.pad(x,((0,(-len(x))%width),(0,0))).reshape(-1,width,channels)
                fft=np.fft.rfft(sig*window[None,:,None],axis=1)
                power+=(np.abs(fft)**2).sum(axis=(0,2),dtype=np.float64)
                count+=len(x)
        except Exception:
            proc.kill()
            raise
        if proc.wait()!=0 or count==0 or not math.isfinite(energy):
            raise ValueError("Decodificação incompleta")
    p=np.concatenate(envelopes)
    above=np.flatnonzero(p >= peak*10**(-24/20))
    start=int(above[0])*64 if len(above) else peak_at
    start=min(start,peak_at)
    power[0]=0
    power/=max(float(power.sum()),1e-24)
    return dict(duration=count/rate, rate=rate, channels=channels, frames=count,
                attack=start/rate, peak_time=peak_at/rate, peak_db=db(peak),
                rms_db=db(math.sqrt(energy/(count*channels))),
                centroid=round(float(power@freq),2), dominant_hz=round(float(freq[power.argmax()]),2),
                bass=round(float(power[freq<250].sum()),5),treble=round(float(power[freq>=4000].sum()),5))

def scan(item):
    path,sig=item
    p=Path(path)
    try:
        data=analyze(p)
        data["sha256"]=digest(p)
        if sig!=signature(p):
            raise ValueError("Alterado durante leitura")
        status='silent' if data['peak_db']<=-120 else ('preview' if 'preview' in p.name.lower() else 'ok')
        return path, sig, status, data
    except Exception as exc:
        status="error"
        try:
            probe=subprocess.run([shutil.which("ffprobe") or "ffprobe","-v","error",
                "-protocol_whitelist","file,pipe","-show_entries","stream=codec_type","-of","csv=p=0",str(p)],
                capture_output=True,text=True,timeout=15)
            if probe.returncode==0 and "video" in probe.stdout and "audio" not in probe.stdout:
                status="no_audio"
        except (OSError, subprocess.TimeoutExpired):
            pass
        return path, sig, status, {"error":str(exc)[:180]}

def refresh(root=ROOT, store=STORE, workers=4, force=False):
    if root is None:
        raise ValueError("Informe --root antes do subcomando ou defina SFX_ROOT.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise ValueError("Instale FFmpeg e ffprobe e confira o PATH.")
    root=Path(root).resolve(strict=True)
    store=Path(store).resolve()
    if store==root or root in store.parents:
        raise ValueError("Coloque o índice fora da biblioteca.")
    media,meta=enumerate_files(root)
    dbpath=store/"library.sqlite"
    def enrich(path, data):
        rel=Path(path).relative_to(root)
        pack=rel.parts[0] if len(rel.parts)>1 else 'Avulsos'
        keywords=meta.get((pack,rel.name),"")
        return dict(data,id=hashlib.sha256(rel.as_posix().encode()).hexdigest()[:16],path=path,pack=pack,
                    text=rel.as_posix().replace("/"," ")+" "+keywords,metadata=bool(keywords))
    if dbpath.is_symlink():
        raise ValueError("Não use link para o índice")
    # When unchanged, operate entirely read-only.
    old={}
    if dbpath.exists():
        with sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True) as reader:
            info=dict(reader.execute("SELECT k,v FROM config"))
            if info.get("root")!=str(root): raise ValueError("Índice associado a outra biblioteca.")
            old={p:(sig,status,json.loads(d)) for p,sig,status,d in reader.execute("SELECT path,sig,status,data FROM clips")}
        reader.close()
    todo=[]; updates=[]
    for path,sig in sorted(media.items()):
        rec=old.get(path)
        if force or not rec or rec[0]!=sig or rec[1]=="error":
            todo.append((path,sig))
        elif rec[2]!=enrich(path,rec[2]):
            updates.append((path,sig,rec[1],rec[2]))
    removed=set(old)-set(media)
    if not (todo or removed or updates) and old and info.get("state")=="ready":
        return stats(store,0)
    store.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (store/".index.lock").open("a") as lock:
        lock_file(lock, wait=False)
        db=sqlite3.connect(dbpath, timeout=15)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS clips(path TEXT PRIMARY KEY,sig TEXT,status TEXT,data TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY,v TEXT)")
            current=dict(db.execute("SELECT k,v FROM config"))
            if current and current.get("root")!=str(root): raise ValueError("Raiz divergente")
            db.executemany("INSERT OR REPLACE INTO config VALUES(?,?)",[("root",str(root)),("state","scanning")])
            db.commit()
            def save(record):
                path,sig,state,data=record
                db.execute("INSERT OR REPLACE INTO clips VALUES(?,?,?,?)",
                           (path,sig,state,json.dumps(enrich(path,data),ensure_ascii=False)))
            for rec in updates: save(rec)
            with ThreadPoolExecutor(max_workers=min(6,max(1,workers))) as pool:
                for i,rec in enumerate(pool.map(scan,todo),1):
                    save(rec)
                    if i%100==0:
                        db.commit()
                        if i%500==0: print(f"{i}/{len(todo)}",file=sys.stderr,flush=True)
            if not root.is_dir() or enumerate_files(root)[0]!=media:
                raise ValueError("A biblioteca mudou durante a análise. Atualize de novo.")
            db.executemany("DELETE FROM clips WHERE path=?",[(p,) for p in removed])
            db.executemany("INSERT OR REPLACE INTO config VALUES(?,?)",
                [("state","ready"),("updated",datetime.now(timezone.utc).isoformat())])
            db.commit()
        finally:
            db.close()
    return stats(store,len(todo))

def records(store=STORE):
    path=(Path(store)/"library.sqlite").resolve()
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        info=dict(db.execute("SELECT k,v FROM config"))
        if info.get("state")!="ready": raise ValueError("Índice incompleto. Execute index para retomar.")
        for state, data in db.execute("SELECT status,data FROM clips ORDER BY path"):
            yield state, json.loads(data)
    finally:
        db.close()

def stats(store=STORE, analyzed=None):
    data=list(records(store))
    clips=[r for st,r in data if st=='ok']
    return dict(total=len(data),analyzed=analyzed,status=dict(Counter(st for st,r in data)),
                formats=dict(Counter(Path(r["path"]).suffix.lower() for st,r in data if "duration" in r)),
                available=len(clips),unique=len(set(r["sha256"] for r in clips)),
                metadata=sum(r.get('metadata',False) for r in clips),
                errors=[r['path'] for st,r in data if st=='error'][:10])

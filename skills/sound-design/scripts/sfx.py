#!/usr/bin/env python3
"""Catálogo local de SFX, busca, planejamento, histórico e prévia de mixagem."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if sys.version_info < (3, 11):
    raise SystemExit("Use Python 3.11 ou superior com NumPy.")
sys.dont_write_bytecode=True
import index_sfx as index
from sfx_events import build_plan
from mix_sfx import render
try:
    from sense import semantic_rank
except ModuleNotFoundError as e:
    if e.name!="sense": raise
    from rank_sfx import rank as semantic_rank

MOTION=Path(__file__).resolve().parents[2]/"video-production-workflow"/"scripts"/"client_motion.py"

def verify_dest(path, args):
    dest=path.resolve()
    for folder in (args.root,index.ROOT):
        if folder is None: continue
        original=folder.resolve()
        if original==dest or original in dest.parents:
            raise ValueError("Mantenha os originais intactos. Escolha uma pasta fora da biblioteca.")
    return dest

def load(path):
    return json.loads(Path(path).read_text(encoding="utf8"))

def save(path,obj):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    text=json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)
    with path.open("x",encoding="utf8") as f:
        f.write(text+"\n")

def client_catalog(args):
    if not MOTION.is_file():
        raise ValueError("Instale video-production-workflow ao lado de sound-design para consultar aprovações.")
    cmd=[sys.executable,"-B",str(MOTION),"find","--root",str(args.client_root),"--client",args.client,"--kind","som"]
    if getattr(args,"approved",None):
        cmd+=["--id",args.approved[0],"--version",args.approved[1]]
    r=subprocess.run(cmd,capture_output=True,encoding="utf-8",env={**os.environ,"PYTHONIOENCODING":"utf-8"})
    if r.returncode not in [0,1] or not r.stdout:
        raise ValueError("Biblioteca do cliente inválida. Confira cliente, pasta e permissões.")
    return json.loads(r.stdout)["items"]

def history(store,client,used=None):
    """Bounded usage history. Do not interpret auditions as approvals."""
    if not client: return []
    folder=store/"recent"
    path=folder/(client+".json")
    if folder.is_symlink() or path.is_symlink():
        raise ValueError("Histórico não pode ser link.")
    def read():
        if not path.exists(): return []
        data=load(path)
        if data.get("client")!=client: raise ValueError("Histórico de outro cliente.")
        return data["items"]
    if used is None: return read()
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (folder/".lock").open("a") as f:
        index.lock_file(f)
        items=(read()+used)[-40:]
        with tempfile.NamedTemporaryFile("w",dir=folder,delete=False) as temp:
            json.dump(dict(client=client,items=items),temp)
        os.replace(temp.name,path)
    return items

def approved(args,rows):
    data=client_catalog(args)
    if args.action=="recall" and not args.approved:
        return data
    if len(data)!=1 or data[0]["source_state"]!="match":
        raise ValueError("A combinação não foi encontrada ou mudou. Confira a fonte.")
    plan=load(args.client_root/data[0]["source"])
    if plan.get("client")!=args.client or plan.get("format")!="sfx-plan/1":
        raise ValueError("Confira o cliente ou a fonte do plano.")
    known={r["id"]:r for r in rows}
    approved_event=data[0]["part"]
    layers=[x for x in plan["layers"] if x.get("event")==approved_event]
    if not layers:
        raise ValueError("A aprovação deve indicar em part o ID exato do evento.")
    ids=[]
    for layer in layers:
        row=known.get(layer["id"])
        if row is None or row["sha256"]!=layer["sha256"] or index.digest(Path(row["path"]))!=row["sha256"]:
            raise ValueError("A origem de uma camada mudou. Atualize o plano com a versão correta.")
        ids.append(layer["id"])
    return {"record":data[0],"ids":ids,"layers":layers}

def reuse(spec, preference):
    """Copy a verified combination. Never inherit timing or proof from an old edit."""
    for event in spec.get("events",[]):
        if "reuse" not in event:
            continue
        if not preference or any(k in event for k in ("layers","asset_id","query")):
            raise ValueError("Para reuse, selecione --approved ID VERSÃO e não combine origens.")
        layers=[x for x in preference["layers"] if x["event"]==event["reuse"]]
        if not layers:
            raise ValueError("Evento não localizado na referência aprovada.")
        event["layers"]=[]
        for layer in layers:
            settings={k:layer[k] for k in ("anchor","level_db","offset_ms","pan","role")}
            settings.update(asset_id=layer["id"],trim_ms=layer.get("trim_ms"))
            if "confirmed_frame" in layer:
                settings["kind"]="confirm"
            event["layers"].append(settings)

def main():
    ap=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    ap.add_argument("--root",type=Path,default=index.ROOT)
    ap.add_argument("--store",type=Path,default=index.STORE)
    sub=ap.add_subparsers(dest="action",required=True)
    import music_map
    music_map.register(sub)
    ind=sub.add_parser("index")
    ind.add_argument("--workers",type=int,default=4,choices=range(1,7))
    ind.add_argument("--force",action="store_true")
    sub.add_parser("stats")
    s=sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--limit",type=int,default=5,choices=range(1,51))
    s.add_argument("--max-duration",type=float)
    s.add_argument("--exclude",action="append",default=[])
    p=sub.add_parser("plan")
    p.add_argument("events",type=Path)
    p.add_argument("--out",required=True,type=Path)
    m=sub.add_parser("mix")
    m.add_argument("plan",type=Path)
    m.add_argument("--out",required=True,type=Path)
    m.add_argument("--pad-layers",action="store_true")
    m.add_argument("--trial",action="store_true",help="Prévia sem registro de uso")
    r=sub.add_parser("recall")
    for group in [s,p,r]:
        group.add_argument("--client",required=group is r)
        group.add_argument("--client-root",type=Path,required=group is r)
        group.add_argument("--approved",nargs=2,metavar=("ID","VERSION"))
    args=ap.parse_args()
    verify_dest(args.store,args)
    if hasattr(args,"out"):
        verify_dest(args.out,args)
        if args.out.exists() or args.out.is_symlink(): raise ValueError("Escolha uma saída nova.")
    if args.action=="music": return music_map.analyze(args)
    if args.action=="index":
        return index.refresh(args.root,args.store,args.workers,args.force)
    if args.action=="stats":
        return index.stats(args.store)
    if args.action=="mix":
        plan=load(args.plan)
        client=plan.get("client")
        if plan.get("format")!="sfx-plan/1":
            raise ValueError("Use a saída do comando plan.")
    else:
        client=args.client
        if (args.approved and not args.client_root) or (args.client_root and not client):
            raise ValueError("Informe --client e --client-root para consultar uma aprovação.")
    if client is not None and not re.fullmatch("[a-z0-9][a-z0-9._-]{0,79}",str(client)):
        raise ValueError("Use um identificador de cliente simples em minúsculas.")
    if args.action=="mix":
        if args.pad_layers: plan["pad_layers"]=True
        report=render(plan,args.out)
        if client and not args.trial and plan["layers"]:
            history(args.store,client,[dict(id=x["id"],sha256=x["sha256"]) for x in plan["layers"]])
        return dict(output=str(args.out),layers=len(report["layers"]),skipped=plan["skipped"],
                    mix_peak_db=report["mix_peak_db"],samples=report["samples"])
    if args.action=="recall" and not args.approved: return client_catalog(args)
    status=index.refresh(args.root,args.store)
    if status['errors']: print(f"{status['status']['error']} falha(s). Confira stats.",file=sys.stderr)
    rows=[r for st,r in index.records(args.store) if st=="ok"]
    if len(set(r["id"] for r in rows))!=len(rows):
        raise ValueError("Conflito de identificadores. Confira o índice.")
    if args.action=="recall": return approved(args,rows)
    hashes={r["id"]:r["sha256"] for r in rows}
    recent=[r["id"] for r in history(args.store,client) if hashes.get(r["id"])==r["sha256"]]
    preference=approved(args,rows) if args.approved else None
    prefer=preference["ids"] if preference else []
    if args.action=="search":
        matches=semantic_rank(rows,args.query,limit=args.limit,exclude=args.exclude,
                              recent=recent[-20:],prefer=prefer,max_duration=args.max_duration)
        return [{k:v for k,v in r.items() if k not in ("text","metadata","frames")} for r in matches]
    spec=load(args.events)
    if not isinstance(spec,dict) or spec.get("client",client)!=client:
        raise ValueError("Confira o mapa e o cliente na chamada.")
    reuse(spec,preference)
    plan=build_plan(spec,rows,semantic_rank,recent=recent,prefer=prefer,explicit_motion=True)
    plan.update(client=client,format="sfx-plan/1")
    if preference:
        plan["approved_reference"]=args.approved
    save(args.out,plan)
    return dict(output=str(args.out),layers=len(plan["layers"]),skipped=plan["skipped"])

if __name__=="__main__":
    try:
        print(json.dumps(main(),ensure_ascii=False,indent=2,allow_nan=False))
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,ZeroDivisionError,subprocess.SubprocessError,index.sqlite3.Error) as exc:
        print(f"Falha no fluxo de áudio. {exc}",file=sys.stderr)
        sys.exit(2)

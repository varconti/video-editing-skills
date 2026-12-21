#!/usr/bin/env python3
"""Review picture edits and nearby audio attacks in a local render. No approval or timeline changes."""
import argparse
from fractions import Fraction
import html
import json
import math
from pathlib import Path
import subprocess

try:
    import numpy as np
    import cv2
except ImportError as exc:
    import sys
    print(f'Instale NumPy e OpenCV no ambiente ativo. {exc}', file=sys.stderr)
    raise SystemExit(2)

FF = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-xerror', '-protocol_whitelist', 'file', '-i']
PROBE = ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file']
LABELS = {'matched': 'Previsto com mudança visível', 'not_detected': 'Previsto sem salto nítido',
          'unexpected': 'Mudança sem marcação', 'candidate': 'Mudança a conferir'}


def probe(path):
    meta = json.loads(subprocess.check_output(PROBE+['-show_streams','-of','json',path]))
    video = next((s for s in meta['streams'] if s['codec_type']=='video' and
                  not s.get('disposition',{}).get('attached_pic')), None)
    if not video:
        raise ValueError('Falta uma pista de vídeo.')
    audio = next((s for s in meta['streams'] if s['codec_type']=='audio'), None)
    w, h = video['width'], video['height']
    for side in video.get('side_data_list', []):
        if abs(side.get('rotation',0)) % 180 == 90:
            w,h=h,w
    size = tuple(max(2,round(320*p/max(w,h))) for p in (w,h))
    pts = []
    with subprocess.Popen(PROBE+['-select_streams',str(video['index']),'-show_entries',
                            'frame=best_effort_timestamp_time,duration_time','-of','compact=p=0',path],
                            stdout=subprocess.PIPE, text=True) as p:
        for line in p.stdout:
            row = dict(s.split('=',1) for s in line.strip().split('|') if '=' in s)
            if 'best_effort_timestamp_time' in row:
                pts.append(float(row['best_effort_timestamp_time']))
                final_duration = row.get('duration_time')
    if p.returncode or not pts or not np.isfinite(pts).all() or np.any(np.diff(pts)<=0):
        raise ValueError('PTS de vídeo indisponíveis ou fora de ordem.')
    last = float(final_duration) if final_duration not in (None,'N/A') else 0
    if last<=0 and len(pts)>1:
        last = float(np.median(np.diff(pts)))
    if not math.isfinite(last) or last<=0:
        raise ValueError('Duração do último quadro indisponível.')
    return video, audio, size, np.array(pts+[pts[-1]+last])-pts[0], pts[0]


def planned(path, times):
    if path is None:
        return {}
    spec=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(spec,dict) or ('cuts' in spec)==('scenes' in spec):
        raise ValueError('Use uma lista cuts ou scenes.')
    n=len(times)-1
    if 'fps' in spec:
        fps=float(Fraction(str(spec['fps'])))
        if fps<=0 or np.max(abs(times[:-1]*fps-np.arange(n)))>.5:
            raise ValueError('O fps do mapa diverge dos tempos dos quadros. Confira a versão ou liste os cortes sem presumir fps constante.')
    cuts, cursor={},0
    rows=spec['scenes'] if 'scenes' in spec else spec['cuts']
    if not isinstance(rows,list):
        raise ValueError('Esperava uma lista.')
    for i, row in enumerate(rows):
        row={'frame':row} if type(row) is int else row
        if not isinstance(row,dict):
            raise ValueError('Registro de corte inválido.')
        if 'scenes' in spec:
            f=cursor
            length=row.get('frames')
            if type(length) is not int or length<1 or row.get('start',cursor)!=cursor or row.get('end',cursor+length)!=cursor+length:
                raise ValueError('Revise os limites de cada cena.')
            cursor+=length
            if not i:
                continue
        else:
            f=row.get('frame')
        if type(f) is not int or not 0<f<n or f in cuts:
            raise ValueError('Quadro de corte duplicado, inicial ou fora do vídeo.')
        cuts[f]=str(row.get('id',i+1))
    if 'scenes' in spec and cursor!=n:
        raise ValueError(f'O plano soma {cursor} quadros e o vídeo contém {n}. Confira a versão.')
    return cuts


def pictures(path,video,size):
    w,h=size
    cmd=FF+[path,'-map',f'0:{video["index"]}','-vf',f'scale={w}:{h}:flags=area',
            '-fps_mode','passthrough','-f','rawvideo','-pix_fmt','bgr24','-']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as p:
        while True:
            b=p.stdout.read(w*h*3)
            if not b:
                break
            yield np.frombuffer(b,dtype=np.uint8).reshape(h,w,3)
    if p.returncode:
        raise ValueError('Falha de decodificação da imagem.')


def activity(frames,n):
    diff=np.zeros(n)
    area=np.zeros(n)
    count=0
    for i,im in enumerate(frames):
        if i>=n:
            raise ValueError('Mais quadros decodificados que carimbos de tempo.')
        if i:
            d=cv2.absdiff(im,prev)
            diff[i]=np.mean(d)
            area[i]=np.mean(cv2.cvtColor(d,cv2.COLOR_BGR2GRAY)>22)
        prev=im
        count+=1
    if count!=n:
        raise ValueError(f'Esperava {n} quadros, recebi {count}.')
    # Abrupt colour change across a sizable patch. Compare to local baseline to reject slow pans.
    jumps=[]
    for i in np.flatnonzero((area>=.045)&(diff>=4)):
        near=np.r_[diff[max(i-3,1):i],diff[i+1:i+4]]
        baseline=np.median(near) if len(near) else 0
        if diff[i] >= max(4,baseline*2.35) or (diff[i]>=50 and area[i]>=.55 and diff[i]>1.4*baseline):
            jumps.append(int(i))
    return diff,area,jumps


def span(i,j,times):
    return dict(start_frame=i,end_exclusive=j,start_s=round(float(times[i]),6),
                duration_s=round(float(times[j]-times[i]),6))


def pauses(diff,area,times,limit,minimum):
    quiet=(diff<.4)&(area<.001)
    starts=np.flatnonzero(~quiet).tolist()
    starts=[0]+[i for i in starts if i<limit]+[limit]
    body=[span(i,j,times) for i,j in zip(starts,starts[1:]) if j-i>=2 and times[j]-times[i]>=minimum-1e-6]
    last=np.flatnonzero(~quiet)
    return body,span(int(last[-1]) if len(last) else 0,len(diff),times)


def attacks(path,track,vstart):
    if track is None:
        return None
    # Preserve offset to the video clock. Keep channels separate, including opposite polarity.
    offset=float(track['start_time'])-vstart if 'start_time' in track else None
    if offset is None:
        return None
    command=FF+[path,'-map',f'0:{track["index"]}','-af','asetpts=PTS-STARTPTS,aresample=16000:async=1:first_pts=0',
                '-ac','2','-ar','16000','-f','f32le','-']
    length,step=320,64
    window=np.hanning(length)
    buf=np.empty((0,2),dtype=np.float32)
    chunks=[]
    with subprocess.Popen(command,stdout=subprocess.PIPE) as p:
        while True:
            raw=p.stdout.read(16000*2*4)
            if not raw:
                break
            data=np.concatenate((buf,np.frombuffer(raw,dtype='<f4').reshape(-1,2)))
            if len(data)<length:
                break
            frames=np.lib.stride_tricks.sliding_window_view(data,length,axis=0)[::step]
            mag=np.max(np.abs(np.fft.rfft(frames*window,axis=-1)),axis=1)
            spec=np.log1p(mag*2)
            if chunks:
                spec=np.vstack((prev,spec))
            prev=spec[-1]
            chunks.append(np.maximum(np.diff(spec,axis=0),0).mean(axis=1))
            buf=data[len(frames)*step:]
    if p.returncode:
        raise ValueError('Falha de decodificação do áudio.')
    if not chunks:
        return np.array([])
    flux=np.concatenate(chunks)
    if not len(flux):
        return np.array([])
    floor=max(.009,np.percentile(flux,99)*.065)
    peaks=[]
    for i in np.flatnonzero((flux>=floor)&(flux>np.r_[0,flux[:-1]])&(flux>=np.r_[flux[1:],0])):
        if flux[i]<max(flux[max(i-6,0):i+7]) or flux[i]<3*np.median(flux[max(i-25,0):i+26]):
            continue
        peaks.append(float(offset+((i+1)*step+length/2)/16000))
    return np.array(peaks)


def motion(a,b):
    if a is None or b is None:
        return None
    x,y=[cv2.cvtColor(q,cv2.COLOR_BGR2GRAY) for q in (a,b)]
    points=cv2.goodFeaturesToTrack(x,110,.02,8)
    if points is None or len(points)<8:
        return None
    targets,ok,err=cv2.calcOpticalFlowPyrLK(x,y,points,None)
    keep=(ok.ravel()>0)&(err.ravel()<18)
    if keep.sum()<8:
        return None
    fit,mask=cv2.estimateAffinePartial2D(points[keep],targets[keep],ransacReprojThreshold=1.25)
    if fit is None or not np.isfinite(fit).all() or mask.sum()<max(8,len(points)*.55):
        return None
    support=points[keep][mask.ravel()>0].reshape(-1,2)
    if np.any(np.ptp(support,axis=0)<np.array(x.shape[::-1])*.32):
        return None
    mid=np.array(x.shape[::-1])/2
    dx,dy=fit @ np.r_[mid,1] - mid
    return dict(dx_px=round(float(dx),2),dy_px=round(float(dy),2),scale=round(math.hypot(*fit[0,:2]),5),
                support=int(mask.sum()))


def compare(cuts,jumps,has_plan,times,diff,area,peaks,tolerance,window):
    # Exact matches first. A nearby flash cannot explain two planned cuts.
    candidates=set(jumps)
    matching={i:i for i in cuts if i in candidates}
    candidates.difference_update(matching)
    for i in sorted(set(cuts)-matching.keys()):
        nearby=[k for k in range(i-tolerance,i+tolerance+1) if k in candidates]
        if nearby:
            k=min(nearby,key=lambda k:(abs(k-i),-diff[k]))
            matching[i]=k
            candidates.remove(k)
    rows=[]
    for i in sorted(set(cuts)|candidates):
        found=matching.get(i) if i in cuts else i
        state=('matched' if found else 'not_detected') if i in cuts else ('unexpected' if has_plan else 'candidate')
        pos=found or i
        delta=None
        if peaks is not None and len(peaks):
            k=int(np.searchsorted(peaks,times[pos]))
            attack=min(peaks[max(0,k-1):k+1],key=lambda t:abs(t-times[pos]))
            delta=round(float(1000*(attack-times[pos])),2)
        rows.append(dict(id=cuts.get(i),status=state,frame=pos,planned_frame=i if i in cuts else None,
                         detected_frame=found,frame_delta=found-i if state=='matched' else None,
                         time_s=round(float(times[pos]),6),mean_change_255=round(float(diff[pos]),3),
                         changed_fraction=round(float(area[pos]),4),nearest_attack_ms=delta,
                         near_attack=None if delta is None else abs(delta)<=window))
    return sorted(rows,key=lambda r:r['frame'])


def sheets(path,video,size,times,rows,out,maximum):
    if not rows:
        return
    count=min(maximum,len(rows))
    take=np.linspace(0,len(rows)-1,count,dtype=int)
    selected={rows[i]['frame']:rows[i] for i in take}
    wanted={f+k for f in selected for k in (-2,-1,0,1) if 0<=f+k<len(times)-1}
    cache={}
    for idx,frame in enumerate(pictures(path,video,size)):
        if idx in wanted:
            cache[idx]=frame
        f=idx-1
        for cut in ([f,f+1] if idx==len(times)-2 else [f]):
            if cut not in selected:
                continue
            row=selected[cut]
            four=[cache.get(cut+k) for k in (-2,-1,0,1)]
            row['motion_before']=motion(*four[:2])
            row['motion_after']=motion(*four[2:])
            row['sheet']=f'edit-{cut:07}.jpg'
            sheet=np.hstack([pic if pic is not None else np.zeros_like(frame) for pic in four])
            if not cv2.imwrite(str(out/row['sheet']),sheet,[cv2.IMWRITE_JPEG_QUALITY,93]):
                raise ValueError('Erro ao gravar prancha.')
        cache.pop(idx-3,None)


def page(r):
    parts=['''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Emendas da montagem</title>
<style>body{max-width:1180px;margin:0 auto;padding:18px;background:#112521;color:#f4f6ee;font:16px/1.5 system-ui}
h1,h2{line-height:1.15}h2{font-size:20px}small{font-size:14px;color:#b3cfc3}
article{border-top:1px solid #628474;padding:8px 0 25px}img{width:100%;display:block}b{color:#d2f788}
div{display:grid;grid-template-columns:repeat(4,1fr);font-size:14px;text-align:center}span{color:#edcc77}
summary{cursor:pointer}</style><h1>Emendas da montagem</h1>''',
       f'<p>{html.escape(r["file"])} · {r["frames"]} quadros · {len(r["edits"])} pontos de revisão · {r["sheets"]} pranchas</p>',
       f'<p>Trecho quase imóvel no fim de {r["end_hold"]["duration_s"]:.3f} s. '+
       ('Confira a duração escolhida. ' if r['hold_warning'] else '')+
       (f'Pausas do corpo medidas até o quadro {r["tail_frame"]} exclusivo. ' if r['tail_frame'] is not None else '')+
       f'Áudio — {r["audio_status"]}. As marcações são sugestões de revisão.</p>',
       f'<details><summary>Pausas no corpo ({len(r["holds"])})</summary>']
    for h in r['holds']:
        parts.append(f'<p>{h["start_s"]:.3f} s · {h["duration_s"]:.3f} s de duração · quadros {h["start_frame"]}–{h["end_exclusive"]-1}</p>')
    parts.append('</details><p>Um valor de áudio negativo indica ataque antes da imagem. A estimativa de movimento usa o centro da miniatura e a escala entre dois quadros do mesmo lado do corte.</p>')
    for c in r['edits']:
        f=c['frame']
        label=LABELS[c['status']]
        if c['id'] is not None:
            label+=f' · {html.escape(c["id"])}'
        audio='Sem ataque estimado' if c['nearest_attack_ms'] is None else f'Ataque {c["nearest_attack_ms"]:+.0f} ms'
        offset=f' · previsto no quadro {c["planned_frame"]}' if c['frame_delta'] else ''
        parts.append(f'<article><h2><b>{c["time_s"]:.3f} s</b> · {label}</h2><p>{audio} · quadro {f}{offset}</p>')
        if c.get('sheet'):
            parts.append('<div>'+''.join(f'<span>{k:+} · {f+k}</span>' if 0<=f+k<r['frames'] else ' <span>—</span>' for k in (-2,-1,0,1))+'</div>')
            parts.append(f'<img loading="lazy" alt="Vizinhança do quadro {f}" src="{c["sheet"]}">')
            for side,key in [('Antes','motion_before'),('Depois','motion_after')]:
                m=c[key]
                note=f'Δx {m["dx_px"]:+.2f} px · Δy {m["dy_px"]:+.2f} px · escala {m["scale"]:.4f}' if m else 'sem estimativa'
                parts.append(f'<small>{side} · {note} &nbsp; </small>')
        parts.append('</article>')
    return ''.join(parts)+'</html>'


def run(a):
    path=a.media.resolve(strict=True)
    if not path.is_file() or a.out.exists():
        raise ValueError('Use mídia local existente e pasta de saída nova.')
    video,audio,size,times,vstart=probe(path)
    n=len(times)-1
    if a.tail_frame is not None and not 0<=a.tail_frame<n:
        raise ValueError('Início da cartela fora da sequência.')
    cuts=planned(a.plan,times)
    diff,area,jumps=activity(pictures(path,video,size),n)
    holds,last=pauses(diff,area,times,a.tail_frame if a.tail_frame is not None else n,a.freeze)
    peaks=attacks(path,audio,vstart)
    status=('sem pista' if audio is None else 'origem temporal desconhecida' if peaks is None else
            'sem ataques detectados' if not len(peaks) else 'ataques estimados')
    rows=compare(cuts,jumps,a.plan is not None,times,diff,area,peaks,a.tolerance,a.attack_ms)
    report=dict(file=path.name,status='review_only',frames=n,duration_s=float(times[-1]),preview_size=size,
                video_index=video['index'],audio_index=audio['index'] if audio else None,audio_status=status,
                attacks=len(peaks) if peaks is not None else None,planned=len(cuts) if a.plan else None,detected=len(jumps),
                thresholds=dict(freeze_s=a.freeze,hold_warn_s=a.hold_warn,attack_ms=a.attack_ms,tolerance_frames=a.tolerance),
                holds=holds,end_hold=last,tail_frame=a.tail_frame,hold_warning=bool(a.tail_frame is None and a.hold_warn
                and last['duration_s']>a.hold_warn),edits=rows,sheets=min(len(rows),a.max_sheets))
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    sheets(path,video,size,times,rows,a.out,a.max_sheets)
    if sum('sheet' in c for c in rows)!=report['sheets']:
        raise ValueError('Pranchas incompletas.')
    (a.out/'index.html').write_text(page(report),encoding='utf-8')
    (a.out/'review.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('edits','holds')},ensure_ascii=False))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('media',type=Path)
    parser.add_argument('--out',type=Path,required=True,help='nova pasta local')
    parser.add_argument('--plan',type=Path,help='mapa de cenas ou cortes em JSON')
    parser.add_argument('--tail-frame',type=int,help='primeiro quadro da cartela intencional')
    parser.add_argument('--freeze',type=float,default=.6,help='pausa mínima em segundos')
    parser.add_argument('--hold-warn',type=float,help='limiar opcional do repouso final em segundos')
    parser.add_argument('--tolerance',type=int,default=1,help='tolerância de pareamento em quadros')
    parser.add_argument('--attack-ms',type=float,default=80,help='janela de proximidade ao ataque sonoro')
    parser.add_argument('--max-sheets',type=int,default=80,help='máximo de pranchas distribuídas na montagem')
    a=parser.parse_args()
    if any(v is not None and (v<=0 or not math.isfinite(v)) for v in (a.freeze,a.hold_warn,a.attack_ms)) or not 0<=a.tolerance<=30 or a.max_sheets<1:
        parser.error('Use durações e limites positivos, com tolerância entre 0 e 30 quadros.')
    try:
        run(a)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,ZeroDivisionError,cv2.error,OverflowError) as exc:
        parser.exit(2,f'Revisão incompleta. {exc}\n')


if __name__=='__main__':
    main()

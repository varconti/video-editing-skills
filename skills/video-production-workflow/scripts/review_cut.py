#!/usr/bin/env python3
"""Conferência local de uma versão de montagem com uma pasta nova por revisão."""
import argparse, html, json, os, subprocess, sys
from pathlib import Path

root=Path(__file__).resolve().parents[2]
def cli(skill,script,*args,out=None):
    helper=root/skill/'scripts'/script
    if not helper.is_file():
        raise ValueError(f'Instale a skill {skill} ao lado de video-production-workflow. Falta {script}.')
    proc=subprocess.run([sys.executable,'-B','-X','utf8',str(helper),*map(str,args)],
                        capture_output=True,text=True,encoding='utf-8',errors='replace')
    if proc.returncode not in ([0,1] if out else [0]):
        raise ValueError(script+' — '+(proc.stderr or proc.stdout)[-1200:])
    if out:
        value=json.loads(proc.stdout)
        value['file']=Path(value['file']).name
        out.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    return proc.returncode

def read(f):
    return json.loads(f.read_text(encoding='utf-8'))

def dashboard(folder):
    q=read(folder/'technical.json')
    a=q.get('audio_measurement') or {}
    p=read(folder/'pace.json')['films'][0]
    cut=read(folder/'cuts/review.json')
    h=html.escape
    def number(n,digits=2):
        return '—' if n is None else f'{n:.{digits}f}'.replace('.',',')
    def table(headers,rows):
        head=''.join('<th>'+h(s)+'</th>' for s in headers)
        body=''.join('<tr>'+''.join('<td>'+h(str(v))+'</td>' for v in vs)+'</tr>' for vs in rows)
        return '<div><table><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table></div>'
    doc=['''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revisão da montagem</title><style>
body{font:16px/1.55 system-ui,sans-serif;max-width:960px;margin:auto;padding:32px 5%;color:#173338;background:#f6f6ee}
h1,h2{letter-spacing:-.035em;line-height:1.12}h1{font-size:clamp(28px,5vw,46px);overflow-wrap:anywhere;margin:12px 0}
header,small,footer{font:13px/1.5 ui-monospace,monospace}header{letter-spacing:.08em}
section{border-top:1px solid #acbcb7;padding:6px 0 22px;margin-top:18px}
div{overflow:auto}table{font-variant-numeric:tabular-nums;text-align:left;width:100%;font-size:15px;border-collapse:collapse}
td,th{white-space:nowrap;padding:8px 13px;border-bottom:1px solid #dae0d8}th{background:#173d40;color:white}
a{color:#06646c;text-decoration-thickness:1px;text-underline-offset:4px}nav{display:flex;flex-wrap:wrap;gap:12px 24px;margin:18px 0}
summary{cursor:pointer}details{padding-top:12px}footer{margin-top:20px}small{line-height:1.8}
</style><header>REVISÃO INTERNA &nbsp; / &nbsp; MONTAGEM</header>''',
        '<h1>'+h(q['file'])+'</h1>',
        f'<small>{p["frames"]} quadros · {number(p["duration"])} s · {number(a.get("integrated_lufs"),1)} LUFS · {number(a.get("true_peak_dbtp"),1)} dBTP</small>',
        '<nav><a href="pace.html">Ver gráfico de ritmo ↗</a><a href="cuts/index.html">Inspecionar emendas ↗</a><a href="technical.json">Dados técnicos ↗</a></nav>']
    bad=[i['name'] for i in q['expectations'] if not i['match']]
    if bad:doc.append('<b>Especificações divergentes · '+h(', '.join(bad))+'</b>')
    if (folder/'music').exists():
        m=read(folder/'music/music.json')
        doc.append('<section><h2>Trilha e ação</h2>')
        units="seção" if len(m["sections"])==1 else "seções"
        doc.append(f'<p>{number(m["bpm"],1)} BPM · {len(m["beats"])} batidas · {len(m["sections"])} {units} de energia. Tolerância de revisão de {number(m["tolerance_ms"],0)} ms.</p>')
        doc.extend('<p>'+h(note)+'</p>' for note in m['warnings']+p['warnings'])
        if m['checks']:
            doc.append(table(['Origem','ID','Quadro','Tempo (s)','Imagem − batida (ms)'],
                [({'cut':'Corte','event':'Ação','cue':'Marca'}[c['kind']], c['id'], c['frame'], number(c['seconds'],3),
                  number(c['offset_ms'],1)+(' · ouvir' if c['review'] else '')) for c in sorted(m['checks'],key=lambda c:c['frame'])]))
        doc.append('<nav><a href="music/beats.csv">Batidas por quadro</a><a href="music/music.json">Mapa musical</a></nav></section>')
    doc.append('<section><h2>Ritmo visual</h2><p>Confira a leitura nos trechos mais parados e o foco nos picos de movimento.</p>')
    doc.append(table(['Janela','De (s)','Até (s)','Quadros','Cena'],
         [(label,number(w['start']),number(w['end']),str(w['first'])+'–'+str(w['last']),', '.join(map(str,w.get('scenes') or [])))
         for label,key in [('Pausa','quiet_windows'),('Pico','peak_windows')] for w in p[key]]))
    matches=sum(c['status']=='matched' for c in cut['edits'])
    doc.append('</section><section><h2>Emendas e repouso</h2>')
    if cut['planned'] is not None:
        doc.append(f'<p>{matches} de {cut["planned"]} emendas previstas têm salto visual próximo. Movimentos sutis e mudanças de página também merecem conferência.</p>')
    doc.append(f'<p>Repouso final de {number(cut["end_hold"]["duration_s"],3)} s. <a href="cuts/index.html">Abrir as pranchas de quatro quadros ↗</a></p>')
    flags=q['review_intervals']
    doc.append(f'<details><summary>Intervalos técnicos para conferir ({len(flags)})</summary>')
    doc.append(table(['Sinal','Início','Fim'],[(i['kind'],i['start_timecode'],i.get('end_timecode') or 'aberto') for i in flags]))
    doc.append('</details></section><footer>As medições orientam a revisão. Confira leitura, som, marca e transições na reprodução normal antes de decidir.</footer></html>')
    (folder/'index.html').write_text(''.join(doc),encoding='utf-8')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video',type=Path)
    ap.add_argument('--out',type=Path,required=True)
    for k in ['plan','events','music']:
        ap.add_argument('--'+k,type=Path)
    ap.add_argument('--tail-frame',type=int)
    for k in ['expect-size','expect-fps','expect-duration','max-true-peak','first-bar','meter','bpm']:
        ap.add_argument('--'+k)
    ap.add_argument('--require-audio',action='store_true')
    a=ap.parse_args()
    if any(v is not None for v in (a.first_bar,a.meter,a.bpm,a.events)) and not a.music:
        ap.error('Indique a trilha isolada para conferir a música.')
    if a.music and not (a.plan or a.expect_fps):
        ap.error('Forneça o plano ou a taxa de quadros confirmada para mapear a música.')
    f=a.out.resolve()
    if a.out.is_symlink() or not a.video.is_file():ap.error('Confira o vídeo e o destino local.')
    def opts(*keys):
        return sum((['--'+k.replace('_','-'),getattr(a,k)] for k in keys if getattr(a,k) is not None),[])
    started=a.video.stat()
    f.mkdir(mode=0o700,parents=True,exist_ok=False)
    song=[]
    if a.music:
        rate=[] if a.plan else ['--fps',a.expect_fps]
        cli('sound-design','sfx.py','music',a.music,*opts('plan','events','meter','first_bar','bpm'),*rate,'--out',f/'music')
        song=['--music',f/'music/music.json']
    tail=[] if a.tail_frame is None else ['--end-frame',a.tail_frame]
    cli('video-production-workflow','pace.py',a.video,*opts('plan'),*tail,*song,'--out',f/'pace.json','--html',f/'pace.html')
    cli('media-delivery-qc','cut_review.py',a.video,*opts('plan','tail_frame'),'--out',f/'cuts')
    status=cli('media-delivery-qc','check_media.py',a.video,*opts('expect_size','expect_fps','expect_duration','max_true_peak'),
               *(['--require-audio'] if a.require_audio else []),out=f/'technical.json')
    end=a.video.stat()
    if (started.st_ino,started.st_size,started.st_mtime_ns)!=(end.st_ino,end.st_size,end.st_mtime_ns):
        raise ValueError('A mídia mudou durante a leitura. Refaça a revisão com uma versão estável.')
    dashboard(f)
    print(f/'index.html')
    return status

if __name__=='__main__':
    os.umask(0o077)
    try: sys.exit(main())
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        print('Revisão incompleta.',exc,file=sys.stderr)
        sys.exit(2)

"""Mapa rítmico local. As sugestões nunca substituem a ação capturada."""
from pathlib import Path
from fractions import Fraction
import math, json, subprocess, runpy
import numpy as np
from index_sfx import FF, digest

SR, HOP, WIN = 16000, 64, 512
HZ = SR // HOP

def register(sub):
    p = sub.add_parser('music', help='Medir a trilha e conferir as ações do animatic')
    p.add_argument('track', type=Path)
    p.add_argument('--out', type=Path, required=True, help='Nova pasta para music.json, marcadores e mapa opcional')
    p.add_argument('--plan', type=Path, help='Mapa de cenas do film.py')
    p.add_argument('--events', type=Path, help='Eventos SFX globais adicionais, em quadros')
    p.add_argument('--fps', help='Taxa exata, padrão do plano ou 30')
    p.add_argument('--bpm', type=float, help='Andamento ouvido, se conhecido')
    p.add_argument('--meter', type=int, choices=(2,3,4,5,6,7), default=4)
    p.add_argument('--first-bar', type=float, help='Tempo em segundos de um início de compasso conferido')
    p.add_argument('--tolerance-ms', type=float, default=80)
    p.add_argument('--target', type=float, help='Duração desejada em segundos, para alternativas')
    p.add_argument('--flex', type=float, default=0, help='Margem autorizada para comparar durações em segundos')

def features(track):
    # Retain a small envelope, process spectra in bounded chunks.
    pcm = subprocess.check_output([FF,'-nostdin','-v','error','-xerror','-protocol_whitelist','file','-i',str(track.resolve(strict=True)),
            '-map','0:a:0','-ar',str(SR),'-ac','1','-f','f32le','-'])
    x = np.frombuffer(pcm, '<f4')
    if len(x)<WIN or not np.isfinite(x).all():
        raise ValueError('Áudio curto demais ou inválido.')
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x,WIN//2),WIN)[::HOP]
    window = np.hanning(WIN).astype('f')
    out, prev = [], np.zeros(WIN//2-1)
    for start in range(0,len(frames),2048):
        batch = frames[start:start+2048]
        power = np.mean(np.square(batch),axis=1)
        spec = np.log1p(10*np.abs(np.fft.rfft(batch*window))[:,1:-1])
        inc = np.maximum(0,np.diff(spec,axis=0,prepend=prev[None,:]))
        prev = spec[-1]
        out.append(np.stack((inc.mean(1),inc[:,:7].mean(1),power)))
    allfreq,bass,power = np.concatenate(out,axis=1)
    def shape(y):
        y=np.convolve(y,np.hanning(7),'same')
        return np.minimum(1.7,y/max(1e-6,np.quantile(y,.985),y.max()*.16))
    return len(x)/SR, shape(allfreq), shape(bass),power

def pulse(y, requested):
    # Autocorrelation with a preference for recurrent, evenly spaced attacks.
    if len(y)<HZ*3 or np.std(y)<.02:
        return None,0,[],[]
    z=np.maximum(0, y-np.quantile(y,.6))
    n=1<<(2*len(z)-1).bit_length()
    ac=np.fft.irfft(np.abs(np.fft.rfft(z-z.mean(),n))**2,n)[:len(z)]
    ac/=max(ac[0],1e-8)
    lags=np.arange(1,len(z)//2)
    lags=lags[(lags>=HZ*60/200)&(lags<=HZ*60/58)]
    peaks=lags[(ac[lags]>ac[lags-1])&(ac[lags]>=ac[lags+1])]
    def peak(k):
        return float(max(ac[max(1,k-2):k+3],default=0))
    scores=[((ac[k]+.50*peak(k*2)+.24*peak(k*3))*
             (1-.22*abs(np.log2(60*HZ/k/112))),int(k)) for k in peaks]
    options=sorted(scores,reverse=True)[:5]
    alternatives=[round(HZ*60/k,2) for score,k in options if score>max(.16,options[0][0]*.55)]
    if not options or options[0][0]<.26:
        return None,0,[],alternatives
    estimate=requested or HZ*60/options[0][1]
    approx=HZ*60/estimate
    # Refine against multiples of the period so that fractional tempos don't drift.
    if not requested:
        periods=[]
        for i in range(1,min(40,int(len(z)*.7/approx))+1):
            target=round(i*approx)
            width=max(2,round(i*.6))
            lo=max(1,target-width)
            best=lo+np.argmax(ac[lo:target+width+1])
            if ac[best]>.11:
                periods.append(best/i)
        if periods:
            approx=float(np.median(periods[-16:]))
    period=approx/HZ
    if not 0<period<2: raise ValueError('Pulso inválido.')
    phase=np.arange(len(z))%approx
    bins=np.rint(phase).astype(int)%round(approx)
    pulse_energy=np.bincount(bins, weights=z**2,minlength=round(approx))
    smooth=np.zeros_like(pulse_energy)
    for i in range(-12,13):
        smooth+=np.roll(pulse_energy,i)*math.exp(-.5*(i/5)**2)
    seed=int(np.argmax(smooth))
    if seed>approx-3: seed=0
    grid=np.arange(seed,len(z)-1,approx)/HZ
    if len(grid)<5:
        return None,0,[],alternatives
    aligned, hits=[],[]
    for t in grid:
        lo=max(0,round((t-.048)*HZ))
        hi=min(len(z),round((t+.048)*HZ)+1)
        i=lo+int(np.argmax(z[lo:hi]))
        hit=z[i]>.19
        hits.append(hit)
        aligned.append(round(i/HZ if hit else float(t),5))
    strength=peak(round(approx))
    confidence=round(float(min(.99,np.mean(hits)*(.14+1.35*strength))),3)
    if strength<.16 or confidence<.35:
        return None,min(.34,confidence),[],alternatives
    return round(60/period,3),confidence,aligned,alternatives

def bars(beats, meter, first, accent):
    if not beats or len(beats)<meter:
        if first is not None:
            raise ValueError('Faltam batidas para marcar o compasso.')
        return [],'unresolved',0.
    if first is not None:
        idx=int(np.argmin(abs(np.array(beats)-first)))
        if abs(beats[idx]-first)>.090:
            raise ValueError('O início de compasso indicado não coincide com o pulso. Confira o BPM.')
        return beats[idx%meter::meter],'manual',1.
    strengths=[max(accent[max(0,round(b*HZ)-6):round(b*HZ)+7]) for b in beats]
    groups=[np.mean(strengths[i::meter]) for i in range(meter)]
    best=int(np.argmax(groups))
    gap=(groups[best]-sorted(groups)[-2])/max(.01,groups[best])
    return beats[best::meter],'accent_estimate',round(float(gap),3)

def energy(power, duration, beats, meter):
    # Compare linear energy across full beat spans. Move edges just before the attack.
    chunk=HZ//2
    levels=np.array([np.mean(power[i:i+chunk]) for i in range(0,len(power),chunk)])
    db=10*np.log10(np.maximum(levels,1.e-10))
    turns=[]
    if beats:
        bounds=[max(0,round((b-.072)*HZ)) for b in beats]
        span=meter
    else:
        bounds=range(0,len(power),chunk)
        span=3
    for k in range(span,len(bounds)-span):
        lo,mid,hi=bounds[k-span],bounds[k],bounds[k+span]
        before,after=power[lo:mid].mean(),power[mid:hi].mean()
        diff=10*math.log10(max(after,1e-10)/max(before,1e-10))
        if abs(diff)>=3.5 and max(after,before)>1e-8:
            turns.append((float(diff),beats[k] if beats else mid/HZ))
    radius=max(1.49, float(np.median(np.diff(beats)))*meter if beats else 1.5)
    marks=[]
    for change,t in sorted(turns,key=lambda q:-abs(q[0])):
        if beats:
            t=min(beats,key=lambda b:abs(t-b))
        if .5<t<duration-.5 and all(abs(t-x[0])>(radius if change*x[1]>0 else 1.48) for x in marks):
            marks.append((t,change))
    edges=[0]+sorted(t for t,_ in marks)+[duration]
    parts=[]
    for a,b in zip(edges,edges[1:]):
        level=10*np.log10(max(1.e-10,float(power[round(a*HZ):max(round(a*HZ)+1,round(b*HZ))].mean())))
        parts.append(dict(start=a,end=b,level_db=round(level,2)))
    return parts,sorted(t for t,g in marks if g>0),np.round(db,2).tolist()

def durations(target, flex, duration, bars, power):
    """Suggest a single deletion on bar boundaries, conserving the recorded ending."""
    if not target: return []
    def level(t):
        return 10*math.log10(max(1e-10,float(np.mean(power[max(0,int(t*HZ)-25):int(t*HZ)+25]))))
    results=[]
    if abs(duration-target)<=flex+.0001:
        results.append(dict(seconds=duration,omit=None,delta_db=0))
    if duration>target-flex:
        db=[level(t) for t in bars]
        for j,a in enumerate(bars):
            if a<.5:continue
            k=np.searchsorted(bars,a+duration-target-flex-.0001)
            for h in range(max(j+1,int(k)),len(bars)):
                b=bars[h]
                seconds=round(duration-(b-a),5)
                if seconds<target-flex-.0001: break
                if duration-b<.5 or abs(db[h]-db[j])>6 or abs(seconds-target)>flex+.0001:continue
                results.append(dict(seconds=seconds,omit=[a,b],delta_db=round(abs(db[h]-db[j]),2)))
    return sorted(results,key=lambda x:(x['omit'] is not None,abs(x['seconds']-target),x['delta_db']))[:4]


def align(plan, events, fps, info, tol, builder):
    """Read all time markers. Only move explicit graphic cues inside their legal windows."""
    checks,changes=[],[]
    def mark(kind,name,frame):
        if type(frame) is not int or frame<0:
            raise ValueError('Quadro inválido em '+str(name))
        if plan and frame>=plan['frames']:
            raise ValueError('Evento fora da duração do filme.')
        s=float(frame/fps)
        beat=min(info['beats'],key=lambda x:abs(s-x),default=None) if s<info['duration'] else None
        delta=None if beat is None else round((s-beat)*1000,1)
        checks.append(dict(kind=kind,id=str(name),frame=frame,seconds=round(s,6),beat=beat,
                           offset_ms=delta,review=delta is not None and abs(delta)>tol))
    for row in plan.get('scenes',[]):
        if row['start']:mark('cut',row['id'],row['start'])
        for cue in row.get('cues',[]):
            unit=cue.get('musicAnchor')
            at=row['start']+cue['at']
            if unit:
                if unit not in ('beat','bar','drop'):
                    raise ValueError('musicAnchor deve ser beat, bar ou drop.')
                if ('confirmedAt' in cue or cue.get('locked') is not False or cue.get('kind')!='graphic'
                    or 'in' not in cue or 'out' not in cue or 'sfx' in cue):
                    raise ValueError('Só grafismos livres sem ação, confirmação ou SFX admitem musicAnchor.')
                points={'beat':info['beats'],'bar':info['bars'] if info['bar_reliable'] else [],
                        'drop':info['drops']}[unit]
                choices=[(round(t*fps),t) for t in points if row['start']+cue['in']<=round(t*fps)<row['start']+cue['out']]
                chosen=min(choices,key=lambda x:abs(x[0]-at),default=None)
                changes.append(dict(id=cue['id'],original=at,anchor=unit,
                                    frame=chosen[0] if chosen else None,matched=chosen is not None))
                if chosen:
                    at=chosen[0]
                    cue['at']=at-row['start']
            mark('cue',cue['id'],at)
    for ev in events:
        if 'frame' in ev:mark('event',ev['id'],ev['frame'])
        elif ev.get('cue') not in plan.get('cueMap',{}):
            raise ValueError('Evento sem quadro ou cue válido.')
    info.update(checks=checks,alignment=changes)
    if any(ch['matched'] for ch in changes):
        return builder(plan)

def analyze(args):
    if not (args.bpm is None or 40<=args.bpm<=240) or not (0<=args.flex<=600 and 0<=args.tolerance_ms<=1000):
        raise ValueError('Confira BPM, margem e tolerância.')
    if args.target is not None and not (0<args.target<86400):
        raise ValueError('Duração alvo inválida.')
    def read(p):
        obj=json.loads(p.read_text(encoding='utf-8'))
        if not isinstance(obj,dict):raise ValueError('Esperava um objeto JSON.')
        return obj
    plan={}
    builder=None
    if args.plan:
        builder=runpy.run_path(str(Path(__file__).resolve().parents[2]/'video-production-workflow/scripts/film.py'))['build']
        plan=builder(read(args.plan))
    ev=read(args.events) if args.events else {}
    fps=Fraction(str(args.fps or plan.get('fps',ev.get('fps','30'))))
    if fps<=0 or any(Fraction(str(p.get('fps',fps)))!=fps for p in [plan,ev]):
        raise ValueError('Bases de tempo incompatíveis.')
    if ev and not isinstance(ev.get("events"), list):raise ValueError("Confira o mapa de eventos.")
    if args.plan and ev.get('film') and (not isinstance(ev['film'],str) or Path(ev['film']).resolve()!=args.plan.resolve()):
        raise ValueError('O mapa de eventos aponta para outro filme.')
    track=args.track
    duration,flux,bass,power=features(track)
    if args.first_bar is not None and not (0<=args.first_bar<duration):
        raise ValueError('Início de compasso fora do arquivo.')
    bpm,c,beats,alt=pulse(flux+.28*bass,args.bpm)
    bars_at,source,gap=bars(beats,args.meter,args.first_bar,flux+bass)
    reliable=source=='manual' or (gap>.12 and len(bars_at)>=3)
    parts,drops,levels=energy(power,duration,beats,args.meter)
    target=args.target or plan.get('seconds')
    suggestions=durations(target,args.flex,duration,bars_at if reliable else [],power)
    notices=[]
    if not beats:notices.append('Pulso inconclusivo. Use as mudanças de energia e a escuta.')
    elif not reliable:notices.append('Primeiro tempo incerto. Confira o compasso com --first-bar antes de alinhar por barras.')
    if plan and abs(duration-plan['seconds'])>float(1/fps):
        notices.append('Durações diferentes. Os deslocamentos pressupõem que a faixa começa no zero da sequência.')
    if target and not suggestions:
        notices.append('Sem opção local de duração que preserve o final dentro da margem.')
    info=dict(format='music/1',track=track.name,sha256=digest(track),duration=duration,fps=str(fps),
              bpm=bpm,bpm_hint=args.bpm,confidence=c,other_candidates=alt,beats=beats,meter=args.meter,
              bars=bars_at,bar_basis=source,bar_margin=gap,bar_reliable=reliable,
              sections=parts,drops=drops,level_db=levels,level_step=(HZ//2)/HZ,
              suggestions=suggestions,target=target,flex=args.flex,warnings=notices,tolerance_ms=args.tolerance_ms)
    revised=align(plan,ev.get('events',[]),fps,info,args.tolerance_ms,builder)
    info['markers']=[dict(index=i,seconds=t,frame=round(t*fps),bar=t in bars_at and reliable)
                     for i,t in enumerate(beats)]
    args.out.mkdir(parents=True,mode=0o700,exist_ok=False)
    for name,obj in [('music',info),('animatic',revised)]:
        if obj:
            with (args.out/(name+'.json')).open('x',encoding='utf-8') as f:
                json.dump(obj,f,indent=2,allow_nan=False,ensure_ascii=False)
    with (args.out/'beats.csv').open('x',encoding='utf-8') as f:
        f.write('beat,seconds,frame,bar\n')
        for item in info['markers']:
            f.write('{index},{seconds},{frame},{bar}\n'.format(**item))
    return dict(output=str(args.out),bpm=bpm,confidence=c,beats=len(beats),bars=len(bars_at),
                bar_reliable=reliable,sections=len(parts),check_offsets=sum(x['review'] for x in info['checks']),
                synced=bool(revised),warnings=notices)

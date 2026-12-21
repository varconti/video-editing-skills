#!/usr/bin/env python3
"""Local media inspection, transcription and source-to-edit caption mapping."""
import argparse, json, math, os, subprocess
from fractions import Fraction
from pathlib import Path

FFMPEG='ffmpeg'
FFPROBE='ffprobe'
WHISPER='whisper-cli'
MODEL=os.environ.get('WHISPER_MODEL') or None

def local_file(value):
    path=Path(value).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError(f'Expected a local file: {path}')
    return path

def probe(source):
    r=subprocess.run([FFPROBE,'-v','error','-protocol_whitelist','file','-show_streams','-show_format','-of','json',str(source)],check=True,capture_output=True,text=True)
    return json.loads(r.stdout)

def validate(plan):
    fps=float(Fraction(str(plan['fps']))); duration=float(plan['source_duration_seconds']); segments=plan['segments']
    if not math.isfinite(fps) or fps<=0 or not math.isfinite(duration) or duration<=0 or not segments:raise ValueError('Invalid fps, source duration or empty edit')
    cursor=0
    for segment in segments:
        a,b,t=(float(segment[k]) for k in ['source_in_seconds','source_out_seconds','timeline_in_seconds'])
        if not all(math.isfinite(x) for x in [a,b,t]) or not (0<=a<b<=duration+1/fps):raise ValueError('Invalid source range')
        if abs(t-cursor)>0.51/fps:raise ValueError('Edit has an overlap/gap: supply a contiguous, ordered paper edit')
        cursor=t+b-a
    return cursor

def words_from_whisper(data):
    words=[]
    for segment in data['transcription']:
        current=None
        for token in segment.get('tokens',[]):
            text=token['text']; a=token['offsets']['from']; b=token['offsets']['to']
            if text.startswith('[_') or a<0 or b<a:continue
            if text.startswith(' ') or current is None:
                if current:words.append(current)
                current={'text':text,'startMs':a,'endMs':b,'timestampMs':a,'confidence':token.get('p')}
            else:
                current['text']+=text;current['endMs']=b
                if token.get('p') is not None:current['confidence']=min(current['confidence'] or 1,token['p'])
        if current:words.append(current)
    if not words:raise ValueError('No token timestamps. Transcribe with whisper-cli -ojf')
    # Whisper can assign a whole word zero duration. Preserve its text by
    # merging it with an adjacent measured word, rather than inventing timing.
    merged=[];prefix=[]
    for word in words:
        if word['endMs']<=word['startMs']:prefix.append(word);continue
        if prefix:
            word={**word,'text':''.join(w['text'] for w in prefix)+word['text'],'startMs':prefix[0]['startMs'],'timestampMs':prefix[0]['startMs']}
            prefix=[]
        merged.append(word)
    if prefix and merged:merged[-1]['text']+=''.join(w['text'] for w in prefix)
    if not merged:raise ValueError('All words have zero duration. Check token timestamps.')
    return merged

def stamp(ms):
    seconds,ms=divmod(round(ms),1000);minutes,seconds=divmod(seconds,60);hours,minutes=divmod(minutes,60)
    return f'{hours:02}:{minutes:02}:{seconds:02},{ms:03}'

def captions(transcript,plan,out):
    duration=validate(plan);words=words_from_whisper(transcript);out.mkdir(mode=0o700,parents=True,exist_ok=False)
    edited=[];cues=[];review=[]
    for i,segment in enumerate(plan['segments'],1):
        a,b,t=(float(segment[k])*1000 for k in ('source_in_seconds','source_out_seconds','timeline_in_seconds'))
        selected=[];group=[]
        def flush():
            if group:
                start=group[0]['startMs']+t;end=group[-1]['endMs']+t
                if end>start:cues.append((start,end,''.join(w['text'] for w in group).strip()))
                group.clear()
        for w in words:
            if not (w['endMs']>a and w['startMs']<b):continue
            n={**w,'startMs':round(max(a,w['startMs'])-a),'endMs':round(min(b,w['endMs'])-a),'timestampMs':round(max(a,w['startMs'])-a)}
            if n['endMs']<=n['startMs']:continue
            selected.append(n);edited.append({**n,'startMs':round(n['startMs']+t),'endMs':round(n['endMs']+t),'timestampMs':round(n['timestampMs']+t)})
            if group and (len(''.join(v['text'] for v in group)+n['text'])>34 or len(group)>=6):flush()
            group.append(n)
            if n['text'].rstrip().endswith(('.','?','!')):flush()
            if n['confidence'] is not None and n['confidence']<.6:review.append({'clip':i,'source_seconds':w['startMs']/1000,'text':w['text'],'confidence':n['confidence']})
        flush()
        (out/f'words-clip-{i}.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'captions.srt').write_text('\n\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{text}' for i,(a,b,text) in enumerate(cues,1))+'\n',encoding='utf-8')
    (out/'words-edit.json').write_text(json.dumps(edited,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'review.json').write_text(json.dumps({'timings':'ASR estimates; zero-duration words merged with an adjacent measured word; verify sync by playback','duration_seconds':duration,'low_confidence_words':review},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'duration_seconds':duration,'cues':len(cues),'words':len(edited),'review_words':len(review)}))

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('inspect');q.add_argument('source',type=Path)
    q=sub.add_parser('transcribe');q.add_argument('source',type=Path);q.add_argument('output_dir',type=Path);q.add_argument('--language',default='pt');q.add_argument('--model',type=Path,default=MODEL)
    q=sub.add_parser('check-plan');q.add_argument('plan',type=Path)
    q=sub.add_parser('captions');q.add_argument('transcript',type=Path);q.add_argument('plan',type=Path);q.add_argument('output_dir',type=Path)
    a=p.parse_args()
    if a.command in ('inspect','transcribe'):a.source=local_file(a.source)
    if a.command=='inspect':
        data=probe(a.source)
        print(json.dumps({'path':str(a.source.resolve()),'duration_seconds':data['format'].get('duration'),'streams':[{k:s.get(k) for k in ['codec_type','codec_name','width','height','r_frame_rate','avg_frame_rate','sample_rate','channels','pix_fmt']} for s in data['streams']]},indent=2))
    elif a.command=='transcribe':
        if a.model is None:p.error('Supply a local whisper.cpp model with --model or WHISPER_MODEL')
        a.model=local_file(a.model)
        a.output_dir.mkdir(mode=0o700,parents=True,exist_ok=False)
        wav=a.output_dir/'source-16k.wav';prefix=a.output_dir/'transcript'
        subprocess.run([FFMPEG,'-v','error','-nostdin','-protocol_whitelist','file','-n','-i',str(a.source),'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',str(wav)],check=True)
        with (a.output_dir/'whisper.log').open('w') as log:
            subprocess.run([WHISPER,'-m',str(a.model),'-f',str(wav),'-l',a.language,'-osrt','-ojf','-of',str(prefix)],stdout=log,stderr=log,check=True)
        print(json.dumps({'transcript':str(prefix.with_suffix('.json')),'srt':str(prefix.with_suffix('.srt'))}))
    elif a.command=='check-plan':print(json.dumps({'valid':True,'duration_seconds':validate(json.loads(a.plan.read_text(encoding='utf-8')))}))
    else:captions(json.loads(a.transcript.read_text(encoding='utf-8')),json.loads(a.plan.read_text(encoding='utf-8')),a.output_dir)
if __name__=='__main__':
    try:
        main()
    except (OSError,KeyError,ValueError,TypeError,ZeroDivisionError,subprocess.SubprocessError) as exc:
        import sys
        print(f'Action incomplete. {exc}',file=sys.stderr)
        sys.exit(2)

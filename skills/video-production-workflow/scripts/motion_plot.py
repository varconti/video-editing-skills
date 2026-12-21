#!/usr/bin/env python3
"""Gera uma visualização offline de um JSON do motion_probe, sem anexar o vídeo."""
import argparse
import json
from pathlib import Path

PAGE = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Leitura de movimento</title>
<style>
*{box-sizing:border-box}body{background:#161815;color:#f5f5ed;margin:0 auto;max-width:1050px;padding:4vw;font:16px/1.45 -apple-system,Arial,sans-serif}
h1{font-size:clamp(30px,5vw,55px);line-height:1.04;letter-spacing:-.045em;font-weight:570;margin:.25em 0}
p,small{color:#bcc0b6}small{font:12px monospace;text-transform:uppercase;letter-spacing:.08em}
section{border-top:1px solid #474b45;margin-top:18px;padding:16px 0 4px}
div,header{display:flex;gap:10px;align-items:center;flex-wrap:wrap}header{justify-content:space-between}
select,button{border:1px solid #62665f;border-radius:8px;background:#252921;color:inherit;font:inherit;padding:8px;cursor:pointer}
input{flex:1;min-width:100px;accent-color:#d8fd75}canvas{display:block;width:100%;height:168px;margin-top:9px}
strong,output{font-variant-numeric:tabular-nums}strong{color:#d8fd75;font-size:21px}
#status{font:13px/1.6 monospace;color:#d7dbc9;margin:14px 0}#name{overflow-wrap:anywhere;font-size:14px}
</style>
<main><small id="name"></small><h1>Leitura de movimento</h1>
<p>Arraste a régua ou use as setas. O eixo horizontal segue o tempo do vídeo.</p>
<div><select id="zone" aria-label="Região"></select><select id="metric" aria-label="Métrica"></select></div>
<section><header><span id="la"></span><strong id="va"></strong></header><canvas id="a"></canvas></section>
<section><header><span id="lb"></span><strong id="vb"></strong></header><canvas id="b"></canvas></section>
<div><button id="prev" aria-label="Voltar um quadro">−1</button><input type="range" id="seek" aria-label="Quadro" min="0" value="0"><button id="next" aria-label="Avançar um quadro">+1</button></div>
<div id="status"></div>
<p>Medidas aparentes em tela. A confiança indica a consistência do rastreamento local. Pequenos erros podem ficar mais visíveis na velocidade e na aceleração. As lacunas indicam ausência de medida.</p></main>
<script>
const data=__DATA__, get=id=>document.getElementById(id), pos=get('seek');
const pairs=[
['Escala','scale','×','Variação de escala','scale_per_s','×/s'],
['Distância por quadro','step_px','px','Velocidade','speed_px_s','px/s'],
['Velocidade','speed_px_s','px/s','Aceleração tangencial estimada','speed_change_px_s2','px/s²'],
['Rotação','rotation_deg','°','Velocidade angular','rotation_deg_s','°/s'],
['Posição horizontal','x','px','Velocidade horizontal','vx_px_s','px/s'],
['Posição vertical','y','px','Velocidade vertical','vy_px_s','px/s']];
const fmt=x=>Number.isFinite(x)?x.toLocaleString('pt-BR',{maximumFractionDigits:3}):'—';
for(const track of Object.keys(data.tracks))get('zone').add(new Option(track,track));
pairs.forEach(([name],i)=>get('metric').add(new Option(name,String(i))));
pos.max=data.count-1;pos.value=Math.floor(data.count/2);
get('name').textContent=data.source+'  /  '+data.count+' quadros';
function draw(id,title,key,unit,rows,i){
 const c=get(id),g=c.getContext('2d'),w=c.clientWidth,h=c.clientHeight;
 c.width=w*2;c.height=h*2;g.scale(2,2);
 get('l'+id).textContent=title;get('v'+id).textContent=fmt(rows[i][key])+' '+unit;
 const vals=rows.map(x=>x[key]).filter(Number.isFinite);
 if(!vals.length)return;
 let lo=Infinity,hi=-Infinity;
 for(const v of vals){lo=Math.min(lo,v);hi=Math.max(hi,v)}
 if(lo===hi){lo-=.5;hi+=.5}
 const x=r=>65+(w-77)*(r.time_s-rows[0].time_s)/(rows.at(-1).time_s-rows[0].time_s);
 const y=v=>12+(h-28)*(hi-v)/(hi-lo);
 g.font='11px monospace';g.fillStyle='#bec1b7';g.textBaseline='middle';
 for(const v of [hi,(hi+lo)/2,lo]){g.fillText(fmt(v),0,y(v),60);g.fillRect(65,y(v),w-75,.45)}
 g.fillRect(x(rows[i]),2,1,h-6);g.strokeStyle=id==='a'?'#d8fd75':'#bcb4ff';g.lineWidth=2;
 let pen=false;g.beginPath();
 for(const r of rows){
   if(!Number.isFinite(r[key])){pen=false;continue}
   if(pen)g.lineTo(x(r),y(r[key]));else g.moveTo(x(r),y(r[key]));pen=true
 }
 g.stroke();g.fillStyle=g.strokeStyle;
 if(Number.isFinite(rows[i][key])){g.beginPath();g.arc(x(rows[i]),y(rows[i][key]),4,0,Math.PI*2);g.fill()}
}
function render(){
 let rows=data.tracks[get('zone').value].frames,i=Number(pos.value),r=rows[i],p=pairs[get('metric').value];
 draw('a',...p.slice(0,3),rows,i);draw('b',...p.slice(3),rows,i);
 const state={origin:'início',ok:'medido',insufficient_texture:'pouca textura',lost_or_cut:'perda ou corte',untracked:'sem rastreamento',no_model:'ajuste indisponível',weak_consensus:'pouco consenso'};
 get('status').textContent='Quadro '+r.frame+'  ·  '+fmt(r.time_s)+' s  ·  '+(state[r.status]||r.status)+'  ·  confiança '+fmt(r.confidence)+'  ·  pontos aceitos '+fmt(r.inliers)
}
get('prev').onclick=()=>{pos.stepDown();render()};get('next').onclick=()=>{pos.stepUp();render()};
window.onkeydown=e=>{if(['SELECT','INPUT'].includes(e.target.tagName))return;
 if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();get(e.key==='ArrowLeft'?'prev':'next').click()}};
window.onresize=render;get('zone').onchange=get('metric').onchange=pos.oninput=render;render()
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("page",type=Path)
    args=parser.parse_args()
    try:
        data = json.loads(args.data.read_text(encoding='utf-8'))
        if not data["tracks"] or data["count"] < 2 or args.page.suffix.lower() != ".html":
            parser.error("Indique dados do motion_probe e um arquivo .html novo.")
        for track in data["tracks"].values():
            rows = track["frames"]
            if len(rows)!=data["count"] or any(b["time_s"]<=a["time_s"] for a,b in zip(rows,rows[1:])):
                parser.error("Duração ou tempos inconsistentes.")
        safe = json.dumps(data,allow_nan=False,separators=(',',':')).replace("<","\\u003c")
        with args.page.open("x",encoding="utf-8") as page:
            page.write(PAGE.replace("__DATA__",safe))
    except (ValueError,OSError,TypeError,KeyError,AttributeError) as err:
        parser.error(str(err))


if __name__=="__main__":
    main()

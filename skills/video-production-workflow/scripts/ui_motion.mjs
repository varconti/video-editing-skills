// Frame samples, independent of a browser clock. Supply absolute timeline frames.
export const curves = Object.freeze({
  enter:[.17,.84,.26,1], exit:[.44,0,.82,.54], shift:[.38,0,.18,1], contact:[.17,.73,.32,1]
})
function tween(x, [a,b,c,d]){
  if (x<=0||x>=1) return x<=0?0:1
  const cubic=(u,v,t)=>3*(1-t)**2*t*u+3*(1-t)*t*t*v+t**3
  let l=0,h=1
  for(let i=0;i<24;i++){
    const t=(l+h)/2
    if(cubic(a,c,t)<x) l=t
    else h=t
  }
  return cubic(b,d,(l+h)/2)
}
const frame=n=>Number.isSafeInteger(n)&&n>=0
function rate(value){
  const parts=String(value).split('/').map(Number)
  const fps=parts[0]/(parts[1]??1)
  if(parts.length>2||!Number.isFinite(fps)||fps<=0||fps>240)throw Error('Confira fps')
  return fps
}
// The first frame of each layer remains attached to its specified event.
// The exit flag animates departure from its start, not the last visible frame.
export function groupAt(f,{at,fps,items=1,exit=false,reduced=false,travel=10,staggerMs=38,durationMs=220}){
  if(!frame(f)||!frame(at)||!frame(items)||items<1||items>200||
    ![travel,staggerMs,durationMs].every(Number.isFinite)||staggerMs<0||durationMs<=0)
    throw Error('Confira quadros, duração e grupo')
  const hz=rate(fps)
  const span=Math.max(1,Math.round(hz*durationMs*(exit ? .68 : 1)/1000))
  return Array.from({length:items},(_,i)=>{
    const start=at+Math.round((reduced||exit?0:Math.min(180,i*staggerMs))*hz/1000)
    const p=reduced?Number(f>=start):tween((f-start)/span,exit?curves.exit:curves.enter)
    const opacity=exit?1-p:p
    return {start,opacity,y:reduced?0:(1-opacity)*travel*(exit?-.38:1),end:start+(reduced?0:span)}
  })
}
export function actionAt(f,{fps,press,processing=press,result=null,outcome='success',basis,confirmedAt,
                             reduced=false,frequent=false,keyboard=false}){
  if(!frame(f)||!frame(press)||!frame(processing)||processing<press||
    !['success','error'].includes(outcome))throw Error('Confira o gesto e o processamento')
  if(result!==null&&(!frame(result)||result<processing||!frame(confirmedAt)||result<confirmedAt||
    typeof basis!=='string'||!basis.trim()))throw Error('Resultado exige quadro comprovado e fonte')
  const hz=rate(fps), staticMode=keyboard||reduced||frequent
  const state=result!==null&&f>=result?outcome:f>=processing?'processing':f>=press?'press':'idle'
  const atResult=state==='success'||state==='error'
  const dt=(f-press)*1000/hz
  const down=dt<0||atResult||staticMode?0:dt<62?tween(dt/62,curves.contact):1-tween((dt-62)/122,curves.enter)
  const reveal=!atResult?0:staticMode?1:tween((f-result+1)*1000/(hz*180),curves.enter)
  return {state,scale:1-.022*down,resultOpacity:reveal,resultY:staticMode?0:5*(1-reveal),
    busy:state==='processing',showResult:atResult,strokeProgress:reveal}
}
export function fromCues(f,film,{press,processing,result,...opts}){
  const cue=id=>film.cueMap?.[id]
  if(!cue(press)||!cue(processing)||!cue(result))throw Error('Cue ausente no mapa validado')
  const proof=cue(result)
  return actionAt(f,{...opts,fps:film.fps,press:cue(press).at,processing:cue(processing).at,
    result:proof.at,confirmedAt:proof.confirmedAt,basis:proof.basis})
}

#!/usr/bin/env python3
"""Create a shot plan, compute exact edit boundaries, and check independent timeline readbacks."""
import argparse
from fractions import Fraction
import json
from math import ceil
from pathlib import Path
import subprocess

TPS=254016000000
DECISIONS=("beat","focus","curve","texture","blur","sound","editable")
BLUR={"none","ae","generator","captured","other"}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def integer(n,minimum=0):
    return type(n) is int and n>=minimum


def rate(s):
    require(isinstance(s,str) and all(t.isdigit() for t in s.split("/")),"Use rational fps like 30000/1001 or 30")
    f=Fraction(s)
    require(f>0 and (TPS/f).denominator==1, "Check rate, Premiere ticks per frame must be integral")
    return f


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def scaffold(o):
    f=rate(o.fps)
    dims=list(map(int,o.size.lower().split('x')))
    scenes=[]
    for i,s in enumerate(o.shot,1):
        n,_,label=s.partition(":")
        require(label.strip() and int(n)>0,"Shots use 'durationInFrames:short name'")
        scenes.append({"id":f"{i:02}", "name":label.strip(), "frames":int(n),
                       **{k:"" for k in DECISIONS}, "layers":[]})
    plan=dict(project=o.project,fps=str(f),size=dims,sampleRate=o.hz,version=o.version,
              source="",brand="",generator="",pending=[],scenes=scenes)
    build(plan)
    with o.new.open("x",encoding="utf-8") as handle:
        json.dump(plan,handle,ensure_ascii=False,indent=2)
        handle.write("\n")


def collect_cues(row, cursor, points, timeline):
    """Resolve optional speech, gesture or UI anchors on the existing shot clock."""
    cues = row.get("cues", [])
    sid, duration = row["id"], row["frames"]
    require(isinstance(cues, list), f"{sid} cues must be a list")
    for cue in cues:
        require(isinstance(cue, dict), f"{sid} expects a cue object")
        name, at = cue.get("id"), cue.get("at")
        require(isinstance(name, str) and name.strip() and name not in timeline,
                f"{sid} missing or duplicated cue ID {name}")
        require(integer(at) and at < duration, f"{name} anchor must be scene-local")
        require(all(isinstance(cue.get(k), str) and cue[k].strip() for k in ("focus","basis")),
                f"{name} needs focus and basis")
        first, stop = cue.get("in", at), cue.get("out", at+1)
        require(integer(first) and integer(stop) and first <= at < stop <= duration,
                f"{name} visual window must contain the anchor and fit the scene")
        if "confirmedAt" in cue:
            t = cue["confirmedAt"]
            require(integer(t) and t <= first, f"{name} shown before confirmation")
        if "layer" in cue:
            layer = next((v for v in row.get("layers",[]) if v["name"]==cue["layer"]),None)
            require(layer is not None and layer.get("in",0) <= first and stop <= layer.get("out",duration),
                    f"{name} outside visible layer or unknown layer")
        timeline[name] = dict(cue, scene=sid, at=cursor+at, **{"in":cursor+first,"out":cursor+stop})
        if "confirmedAt" in cue:
            timeline[name]["confirmedAt"] = cursor+cue["confirmedAt"]
        for t in {first, at, stop-1}:
            points.update(cursor+k for k in (t-1,t,t+1) if 0<=k<duration)


def build(plan):
    f=rate(plan["fps"])
    hz=plan["sampleRate"]
    require(integer(hz,1),"Bad audio sample rate")
    require(len(plan["size"])==2 and all(integer(x,1) for x in plan["size"]),"Check pixel size")
    require(isinstance(plan["scenes"],list) and plan["scenes"],"Missing picture scenes")
    require(isinstance(plan.get("pending",[]),list),"Pending issues must be a list")
    out=dict(plan,scenes=[],ticksPerFrame=str(int(TPS/f)))
    out.pop("cueMap", None)
    cue_map = {}
    warnings=[]
    for key in ("project","version","source","brand","generator"):
        if not str(plan.get(key) or "").strip():
            warnings.append(f"Missing {key}")
    cursor=0
    ids=set()
    def sample(frame):
        return ceil(frame*hz/f)
    for row in plan["scenes"]:
        sid=row["id"]
        require(isinstance(sid,str) and sid.strip() and sid not in ids, f"Invalid or duplicate scene {sid}")
        ids.add(sid)
        require(integer(row["frames"],1),f"{sid} requires a positive integer number of frames")
        require(str(row.get("name","")).strip(),f"{sid} has no scene name")
        end=cursor+row["frames"]
        for key,value in (("start",cursor),("end",end)):
            if key in row:
                require(integer(row[key]) and row[key]==value,f"{sid} {key} differs from expected {value}")
        missing=[k for k in DECISIONS if not str(row.get(k) or "").strip()]
        if missing:
            warnings.append(sid+" review "+", ".join(missing))
        layers=set()
        for layer in row.get("layers",[]):
            name=layer["name"]
            require(name and name not in layers, f"{sid} duplicate or unnamed layer {name}")
            layers.add(name)
            a=layer.get("in",0)
            b=layer.get("out",row["frames"])
            require(integer(a) and integer(b) and a<b<=row["frames"],f"{sid} layer {name} local range exceeds picture")
            require(layer.get("blur","none") in BLUR,f"{sid} {name} needs one blur owner")
            for prop,owner in layer.get("motion",{}).items():
                require(isinstance(owner,str) and owner in {"ae","generator","premiere","captured","other","static"},
                        f"{sid} {name} {prop} needs a single animation owner")
        points={cursor,(cursor+end-1)//2,end-1}
        for frame in row.get("events",[]):
            require(integer(frame) and frame<row["frames"],f"{sid} event must be scene-local")
            points.update(cursor+i for i in (frame-1,frame,frame+1) if 0<=i<row["frames"])
        collect_cues(row, cursor, points, cue_map)
        out["scenes"].append(dict(row,start=cursor,end=end,startTicks=str(int(cursor*TPS/f)),
                                  endTicks=str(int(end*TPS/f)),audioIn=sample(cursor),audioOut=sample(end),
                                  reviewFrames=sorted(points)))
        cursor=end
    if "frames" in plan:
        require(integer(plan["frames"]) and plan["frames"]==cursor,"Total picture length changed")
    if cue_map:
        out["cueMap"] = cue_map
    out.update(frames=cursor,seconds=float(cursor/f),samples=sample(cursor),review=warnings)
    return out


def check_readback(out, data):
    require(rate(data["fps"])==rate(out["fps"]),"Sequence fps mismatch")
    require(data["size"]==out["size"],"Sequence dimensions mismatch")
    actual=data["cuts"]
    expected=out["scenes"]
    for i,(truth,read) in enumerate(zip(expected,actual),1):
        sid=truth["id"]
        require(read["id"]==sid,f"Clip {i} wrong source identity, expected {sid}")
        for edge in ("start","end"):
            tk=edge+"Ticks"
            require(edge in read or tk in read, f"{sid} missing {edge} readback")
            if tk in read:
                require(str(read[tk])==truth[tk],f"{sid} {tk} should be {truth[tk]}")
            if edge in read:
                require(integer(read[edge]) and read[edge]==truth[edge],f"{sid} {edge} should be frame {truth[edge]}")
        if "source" in truth:
            require(truth["source"]==read.get("source"),f"Wrong linked source on {sid}")
    if len(actual)<len(expected):
        raise ValueError(f"Partial timeline, {len(actual)} matched. First missing frame {expected[len(actual)]['start']}")
    require(len(actual)==len(expected),"More cuts than planned")
    return {"matched":len(actual),"frames":out["frames"]}


def read_ae(out, snapshot, master):
    """Read normalized AE project snapshots. Verify a straight edit of linked scene comps."""
    items=[x for x in snapshot["items"] if "layers" in x]
    comps={x["id"]:x for x in items}
    matches=[x for x in items if x["name"]==master]
    require(len(matches)==1,"Expected one named master composition")
    comp=matches[0]
    fps=rate(out["fps"])
    require(abs(float(fps)-comp["frameRate"])<0.0002,"AE fps differs")
    def frame(seconds):
        n=seconds*float(fps)
        require(abs(n-round(n))<0.02,f"Subframe boundary near {n:.4f}, inspect the AE timing")
        return round(n)
    require(frame(comp["duration"])==out["frames"],"AE master length differs")
    ids={row.get("source",row["name"]):row["id"] for row in out["scenes"]}
    require(len(ids)==len(out["scenes"]),"Use distinct source comp names in straight-cut AE snapshot checks")
    cuts=[]
    notes=[]
    for layer in comp["layers"]:
        if not layer.get("enabled") or not layer.get("hasVideo"):
            continue
        child=comps.get(layer.get("sourceId"))
        if not child:
            notes.append({"masterOnlyLayer":layer["name"]})
            continue
        name=child["name"]
        if name in ids:
            require(sum(x["name"]==name for x in items)==1,f"Ambiguous AE source {name}, compare source IDs in host")
        if name not in ids:
            notes.append({"unmappedMasterComp":name})
            continue
        start,end=frame(layer["inPoint"]),frame(layer["outPoint"])
        users=sorted({x["name"] for x in items if x["id"]!=comp["id"] and
                      any(l.get("sourceId")==child["id"] for l in x["layers"])})
        if users:
            notes.append({"shared":name,"alsoUsedIn":users})
        if (layer.get("timeRemapEnabled") or layer.get("stretch",100)!=100 or
            frame(layer["startTime"])!=start or frame(child["duration"])!=end-start or
            abs(child["frameRate"]-float(fps))>=.0002):
            notes.append({"checkSourceTiming":name})
        cuts.append({"id":ids[name],"start":start,"end":end,"source":name,
                     "compBlur":child.get("motionBlur"),"angle":child.get("shutterAngle")})
    cuts.sort(key=lambda row: row["start"])
    result=check_readback(out,dict(fps=out["fps"],size=[comp["width"],comp["height"]],cuts=cuts))
    return dict(result,review=notes,compBlur=[(x["id"],x["angle"]) for x in cuts if x["compBlur"]])


def stem_info(path,out):
    info=subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file","-select_streams","a:0","-show_entries",
                         "stream=codec_name,sample_rate,duration_ts,time_base,channels","-of","json",str(path.resolve())],
                         check=True,text=True,capture_output=True)
    a=json.loads(info.stdout)["streams"][0]
    require(a["codec_name"].startswith("pcm_"), "Use timeline-length PCM stems for sample checks")
    require(int(a["sample_rate"])==out["sampleRate"], f"{path.name} sample rate mismatch")
    actual=int(a["duration_ts"])*Fraction(a["time_base"])*out["sampleRate"]
    require(actual.denominator==1,f"{path.name} has a fractional sample count")
    return dict(name=path.name,channels=a["channels"],samples=int(actual),delta=int(actual)-out["samples"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    new=sub.add_parser("init",help="Create a new plan without replacing an existing one")
    new.add_argument("new",type=Path)
    for name in ("project","version","fps","size"):
        new.add_argument("--"+name,required=True)
    new.add_argument("--hz",type=int,default=48000)
    new.add_argument("--shot",action="append",required=True,help="'frames:name' in editorial order, repeatable")
    check=sub.add_parser("check",help="Build the frame map on stdout, optionally check an independent readback")
    check.add_argument("plan",type=Path)
    check.add_argument("--readback",type=Path)
    check.add_argument("--ae",type=Path,help="Project snapshot with items, layers and sourceId")
    check.add_argument("--master",help="Exact name of the AE master comp")
    check.add_argument("--stem",action="append",type=Path,default=[])
    check.add_argument("--summary",action="store_true")
    opt=p.parse_args()
    try:
        if opt.command=="init":
            scaffold(opt)
            return
        out=build(read_json(opt.plan))
        if bool(opt.ae)!=bool(opt.master):
            p.error("Use --ae with --master")
        if opt.ae:
            out["aeCheck"]=read_ae(out,read_json(opt.ae),opt.master)
        if opt.readback:
            out["timelineCheck"]=check_readback(out,read_json(opt.readback))
        out["audioCheck"]=[stem_info(x,out) for x in opt.stem]
        if opt.summary:
            out["scenes"]=len(out["scenes"])
        print(json.dumps(out,ensure_ascii=False,indent=2))
        if any(a["delta"] for a in out["audioCheck"]):
            p.exit(1,"PCM differs from exact picture coverage, inspect the sample deltas\n")
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,ZeroDivisionError,OSError,subprocess.CalledProcessError) as e:
        p.error(str(e))


if __name__=="__main__":
    main()

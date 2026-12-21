#!/usr/bin/env python3
"""Compare aligned SDR reference and delivery pictures using FFmpeg/libvmaf."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import statistics
import subprocess
import tempfile


def run(args, **kw):
    job = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)
    if job.returncode:
        raise ValueError(job.stderr[-900:] or str(args[0]) + " failed")
    return job.stdout


def inspect(path):
    if not path.is_file():
        raise ValueError(f"No local file at {path}")
    data = json.loads(run(["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_streams", "-of", "json", str(path)]))
    v = next(s for s in data["streams"] if s["codec_type"] == "video"
             and not s.get("disposition", {}).get("attached_pic"))
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), {})
    if v.get("color_transfer") in ("smpte2084","arib-std-b67") or v.get("color_space","").startswith("bt2020"):
        raise ValueError("Use a color-managed HDR comparison for this input")
    if any(t.get("rotation") for t in v.get("side_data_list", [])):
        raise ValueError("Rotated source, check orientation before comparison")
    return dict(file=path.name, width=v["width"], height=v["height"], frames=int(v["nb_frames"]),
                fps=str(Fraction(v["avg_frame_rate"])), start=v.get("start_time","0"),
                sar=v.get("sample_aspect_ratio","1:1"), matrix=v.get("color_space"),
                transfer=v.get("color_transfer"), primaries=v.get("color_primaries"), range=v.get("color_range"),
                pixel=v.get("pix_fmt"), audio=a.get("codec_name"), audioSeconds=a.get("duration"),
                mbps=round(int(v.get("bit_rate",0))/1e6,3), index=v["index"])


def compare(ref, out, every, plan):
    a,b = inspect(ref),inspect(out)
    if ref.samefile(out):
        raise ValueError("Two different files are required")
    for key in ("width","height","fps","frames","sar","matrix","transfer","primaries","range"):
        if a[key] is not None and b[key] is not None and a[key]!=b[key]:
            raise ValueError(f"Confirm same picture and timing first, {key} differs ({a[key]} vs {b[key]})")
    rate = Fraction(a["fps"])
    if abs(Fraction(a["start"])-Fraction(b["start"]))*rate > Fraction(1,10):
        raise ValueError("Video start timestamps differ")
    scenes = [{"id":"whole film","start":0,"end":a["frames"]}]
    if plan:
        from film import build
        e = build(json.loads(plan.read_text(encoding="utf-8")))
        if (e["frames"], e["size"], Fraction(e["fps"])) != (a["frames"], [a["width"],a["height"]], rate):
            raise ValueError("Plan and actual media differ")
        scenes=e["scenes"]
    # Preserve 10-bit luma in masters. CAMBI full reference measures added banding.
    with tempfile.TemporaryDirectory(prefix="filmqc-") as temp:
        filt=(f"[0:{b['index']}]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p10le[c];"
              f"[1:{a['index']}]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p10le[r];"
              r"[c][r]libvmaf=feature=name=cambi\\:full_ref=true:log_fmt=json:log_path=metrics.json"
              f":n_threads=4:n_subsample={every}:shortest=1:repeatlast=0")
        run(["ffmpeg","-nostdin","-xerror","-v","error","-protocol_whitelist","file","-i",str(out),
             "-protocol_whitelist","file","-i",str(ref),
             "-filter_complex",filt,"-an","-sn","-dn","-f","null","-"], cwd=temp)
        scores=json.loads((Path(temp)/"metrics.json").read_text())["frames"]
    data=[(x["frameNum"],x["metrics"]["vmaf"],x["metrics"]["cambi_full_reference"]) for x in scores]
    if [d[0] for d in data]!=list(range(0,a["frames"],every)):
        raise ValueError("Unexpected sample count or timestamps. Check both files and libvmaf")
    def summarize(rows):
        if not rows:
            return {"samples":0}
        f,v,_=min(rows,key=lambda r:r[1])
        g,_,c=max(rows,key=lambda r:r[2])
        return {"samples":len(rows),"meanVMAF":round(statistics.mean(x[1] for x in rows),3),
                "lowestVMAF":round(v,3),"inspectDetailFrame":f,
                "maxAddedCAMBI":round(c,4),"inspectGradientFrame":g if c>0 else None}
    return {"reference":a,"delivery":b,"every":every,"pictureOnly":True,
            "review":summarize(data),"scenes":{s["id"]:summarize(
                [x for x in data if s["start"]<=x[0]<s["end"]]) for s in scenes}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("master",type=Path)
    p.add_argument("delivery",type=Path)
    p.add_argument("--every",type=int,default=1, help="Sample interval in frames. Default 1 checks all")
    p.add_argument("--plan",type=Path,help="Report by scene as well")
    o=p.parse_args()
    if o.every<1:
        p.error("Interval must be positive")
    try:
        print(json.dumps(compare(o.master.resolve(),o.delivery.resolve(),o.every,o.plan),indent=2))
    except (OSError,ValueError,KeyError,StopIteration,ZeroDivisionError,TypeError) as exc:
        p.error(f"Cannot compare, check frame counts, SDR tags and libvmaf with CAMBI. {exc}")

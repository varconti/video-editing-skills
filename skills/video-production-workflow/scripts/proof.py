#!/usr/bin/env python3
"""Build an offline wipe from the same numbered frame in two local SDR cuts."""
import argparse
import base64
from fractions import Fraction
from html import escape
from pathlib import Path
import subprocess
from compare import inspect


def picture(path, frame, index):
    png=subprocess.check_output(["ffmpeg","-v","fatal","-nostdin","-protocol_whitelist","file","-i",str(path),"-map",f"0:{index}",
                                 "-vf",f"select=eq(n\\,{frame}),format=rgb24","-frames:v","1",
                                 "-c:v","png","-f","image2pipe","-"])
    if not png.startswith(b"\x89PNG"):
        raise ValueError(f"Frame {frame} missing from {path.name}")
    return base64.b64encode(png).decode("ascii")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("a",type=Path)
    p.add_argument("b",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--title",required=True)
    p.add_argument("--labels",nargs=2,default=["Original","Tratamento"])
    p.add_argument("--frame",type=int,required=True,help="Aligned absolute frame starting at 0")
    o=p.parse_args()
    if o.output.exists() or o.output.suffix.lower()!=".html":
        p.error("Choose a new .html output")
    a,b=inspect(o.a.resolve()),inspect(o.b.resolve())
    if (o.frame<0 or o.frame>=min(a["frames"],b["frames"]) or a["sar"]!="1:1" or
        any(a[k]!=b[k] for k in ["width","height","fps","sar"])):
        p.error("Use aligned square-pixel inputs with matching size, fps and valid frame")
    x,y=[picture(path.resolve(),o.frame,meta["index"]) for path,meta in ((o.a,a),(o.b,b))]
    fields=dict(title=escape(o.title),left=escape(o.labels[0]),right=escape(o.labels[1]),
                frame=o.frame,secs=f'{float(o.frame/Fraction(a["fps"])):.3f}',width=a["width"],
                height=a["height"],x=x,y=y)
    template=Path(__file__).with_name("wipe.html").read_text(encoding="utf-8")
    from string import Template
    with o.output.open("x",encoding="utf-8") as dest:
        dest.write(Template(template).substitute(fields))


if __name__=="__main__":
    main()

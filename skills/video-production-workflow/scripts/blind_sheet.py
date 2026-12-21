#!/usr/bin/env python3
"""Prepara uma prancha muda numerada pela ordem visual. Mapa privado em stdout."""
import argparse
import json
from pathlib import Path
import re
import subprocess


def sheet(path, start, frames, count, cols, width):
    if not path.is_file():
        raise ValueError("A fonte deve ser um arquivo local.")
    if start < 0 or not (2 <= count <= min(36, frames)):
        raise ValueError("Use início não negativo e de 2 a 36 amostras, sem exceder a duração.")
    if not 1 <= cols <= 6 or not 120 <= width <= 540:
        raise ValueError("Escolha de 1 a 6 colunas e largura de 120 a 540 px.")
    cols = min(cols, count)
    picks = [start + round(i * (frames-1) / (count-1)) for i in range(count)]
    select = "+".join(f"eq(n,{n})" for n in picks)
    rows = (count+cols-1)//cols
    vf = (f"select='{select}',showinfo,"
          f"scale={width}:540:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,"
          f"tile={cols}x{rows}:nb_frames={count}:padding=4:color=0x343434")
    cmd = ["ffmpeg","-nostdin","-nostats","-hide_banner","-v","info","-xerror",
           "-protocol_whitelist","file","-i",str(path.resolve()),"-map","0:v:0","-map_metadata","-1","-an","-sn","-dn",
           "-vf",vf,"-frames:v","1","-c:v","mjpeg","-q:v","2","-f","image2pipe","pipe:1"]
    run = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    log = run.stderr.decode("utf-8", "replace")
    if run.returncode:
        raise ValueError("Falha ao decodificar o trecho. " + log[-360:])
    pts = re.findall(r"showinfo[^\n]*?\bn:\s*\d+\s+pts:\s*\S+\s+pts_time:\s*(\S+)",log)
    if len(pts)!=count or not run.stdout.startswith(b"\xff\xd8") or not run.stdout.endswith(b"\xff\xd9"):
        raise ValueError(f"Esperados {count} quadros, encontrados {len(pts)}. Confira os limites do vídeo.")
    return run.stdout,[{"cell":i+1,"frame":n,"pts_s":float(pts[i])} for i,n in enumerate(picks)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path,help="Novo JPEG em pasta local neutra")
    p.add_argument("--start",type=int,default=0,help="Primeiro quadro decodificado, a partir de zero")
    p.add_argument("--frames",type=int,required=True,help="Duração em quadros, incluindo o primeiro")
    p.add_argument("--count",type=int,default=12)
    p.add_argument("--cols",type=int,default=4)
    p.add_argument("--width",type=int,default=320)
    args=p.parse_args()
    if args.output.suffix.lower() not in (".jpg",".jpeg") or args.output.exists():
        p.error("Indique um novo nome .jpg ou .jpeg.")
    try:
        data,mapping=sheet(args.source,args.start,args.frames,args.count,args.cols,args.width)
        with args.output.open("xb") as f:
            f.write(data)
        print(json.dumps(mapping,ensure_ascii=False))
    except (OSError,ValueError) as err:
        p.error(str(err))


if __name__=="__main__":
    main()

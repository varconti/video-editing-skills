#!/usr/bin/env python3
"""Build a self-contained, numbered HTML storyboard from an existing film.py plan."""
import argparse
from base64 import b64encode
from fractions import Fraction
from html import escape
import json
from pathlib import Path
import subprocess
from string import Template
from tempfile import TemporaryDirectory

from film import build, integer, rate, read_json, require


def text(value):
    return escape(str(value or "").strip())


def image(path):
    require(path.is_file(), "Imagem local ausente: " + path.name)
    ext = path.suffix.lower()
    require(ext in {".png", ".jpg", ".jpeg"}, "Use PNG ou JPEG")
    raw = path.read_bytes()
    kind = "png" if ext == ".png" else "jpeg"
    valid = (raw.startswith(b"\x89PNG\r\n\x1a\n") and b"IEND" in raw[-12:]) if kind == "png" else (
        raw.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in raw[-16:])
    require(valid, "Assinatura de imagem inválida: " + path.name)
    return f'data:image/{kind};base64,' + b64encode(raw).decode('ascii')


def sample(video, plan, frames):
    """Decode only once, using display-order indices rather than rounded seek times."""
    require(video.is_file(), "Prévia local ausente")
    video = str(video.resolve())
    probe = subprocess.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate,r_frame_rate,nb_frames",
        "-of", "json", video])
    stream = json.loads(probe)["streams"][0]
    fps = rate(plan["fps"])
    require(all(Fraction(stream[k]) == fps for k in ("avg_frame_rate", "r_frame_rate")),
            "Confira a taxa da prévia. Use fps constante e idêntico ao plano.")
    n = stream.get("nb_frames")
    if not n or n == "N/A":
        n = subprocess.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
             "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames",
             "-of", "csv=p=0", video])
    require(int(n) == plan["frames"], "A duração em quadros difere do plano")
    with TemporaryDirectory() as d:
        select = "+".join(f"eq(n\\,{f})" for f in frames)
        filters = "select=" + select + ",scale=960:720:force_original_aspect_ratio=decrease,setsar=1"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file", "-i", video,
                        "-map","0:v:0", "-an", "-vf", filters, "-fps_mode", "passthrough",
                        "-q:v", "2", str(Path(d)/"%06d.jpg")], check=True)
        files = sorted(Path(d).glob("*.jpg"))
        require(len(files)==len(frames), "Faltam quadros da prévia")
        return {k:image(p) for k,p in zip(frames,files)}


def duration(frames, fps):
    seconds = float(frames/fps)
    return (f"{seconds:.2f}".rstrip("0").rstrip(".").replace(".",",") + " s")


def board(plan, root, video):
    fps = rate(plan["fps"])
    shots = plan["scenes"]
    ids = {}
    for shot in shots:
        info = shot.get("board",{})
        require(isinstance(info,dict), "board deve ser um objeto")
        for key in ("image","target","anchor","transition"):
            if key in info:
                require(isinstance(info[key],str), f"Valor inválido em board.{key}")
        frame = info.get("frame",(shot["frames"]-1)//2)
        require(integer(frame) and frame < shot["frames"], f'Cena {shot["id"]}: quadro local inválido')
        if video and not info.get("image"):
            ids[shot["id"]] = frame + shot["start"]
    frames = sample(video,plan,list(ids.values())) if ids else {}
    cards = []
    missing = 0
    for i,shot in enumerate(shots,1):
        b = shot.get("board",{})
        name = text(shot["name"])
        thumb = image(root/b["image"]) if b.get("image") else frames.get(ids.get(shot["id"]))
        target = image(root/b["target"]) if b.get("target") else None
        tags = []
        if thumb:
            tags.append(f'<figure><img src="{thumb}" alt="{name}"></figure>')
        else:
            missing += 1
            tags.append('<figure class="empty">Imagem pendente</figure>')
        if target:
            tags.append(f'<figure><img src="{target}" alt="Quadro de chegada"><span>Chegada</span></figure>')
        span = f'{shot["start"]}–{shot["end"]-1}'
        caption = f'ID {text(shot["id"])} · quadros {span}'
        anchor = text(b.get("anchor") or shot.get("focus"))
        transition = text(b.get("transition"))
        notes = []
        for label, value in (("Olhar",anchor), ("Passagem" if i<len(shots) else "Fecho",transition)):
            if value:
                notes.append(f"<div><dt>{label}</dt><dd>{value}</dd></div>")
        cards.append(f"""<article>
          <header><b>{i:02}</b><h2>{name}</h2><time>{duration(shot["frames"],fps)}</time></header>
          <div class="frames">{''.join(tags)}</div>
          <div class="copy"><small>{caption}</small><p>{text(shot.get("beat"))}</p>
          <dl>{''.join(notes)}</dl></div>
          <button type="button" aria-label="Ampliar cena {i}"></button></article>""")
    status = f"Rascunho · {missing} sem imagem" if missing else "Revisão interna"
    template = Template(Path(__file__).with_name("storyboard.html").read_text(encoding="utf-8"))
    w,h = plan["size"]
    return template.substitute(project=text(plan.get("project")) or "Estudo visual",
        version=text(plan.get("version")), status=status, length=duration(plan["frames"],fps),
        fps=text(plan["fps"]), total=("1 cena" if len(cards)==1 else f"{len(cards)} cenas"), width=w, height=h, cards="\n".join(cards)), missing


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--video", type=Path)
    a = p.parse_args()
    try:
        require(a.output.suffix.lower()==".html" and not a.output.exists(), "Use um novo arquivo .html")
        plan = build(read_json(a.plan))
        page,missing = board(plan, a.plan.parent, a.video)
        with a.output.open('x', encoding="utf-8") as f:
            f.write(page)
        print(json.dumps({"scenes":len(plan["scenes"]),"missing_images":missing,"frames":plan["frames"]}))
    except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError, OSError, subprocess.CalledProcessError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()

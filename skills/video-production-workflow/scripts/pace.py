#!/usr/bin/env python3
"""Localize pausas e picos visuais de uma montagem local. Não altera o corte."""
import argparse
from fractions import Fraction
from html import escape
import json
import math
from pathlib import Path
import subprocess
import sys

try:
    import numpy as np
except ImportError as err:
    raise SystemExit("Instale numpy no ambiente Python em uso para analisar o ritmo visual.") from err

STEP = .10
LAG = .20


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def metadata(video):
    require(video.is_file(), "Escolha um arquivo local.")
    command = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams", "V:0",
               "-show_entries", "frame=best_effort_timestamp_time,duration_time:stream=width,height,duration",
               "-of", "json", str(video.resolve())]
    result = subprocess.run(command, capture_output=True)
    require(not result.returncode and not result.stderr.strip(), "Falha na leitura dos tempos do vídeo.")
    info = json.loads(result.stdout)
    require(info.get("streams") and info.get("frames"), "Faixa de vídeo ausente.")
    track, frames = info["streams"][0], info["frames"]
    times = np.array([float(f["best_effort_timestamp_time"]) for f in frames])
    times -= times[0]
    require(np.isfinite(times).all() and (np.diff(times) > 0).all(), "PTS duplicados ou fora de ordem.")
    total = float(track.get("duration", 0))
    if total <= times[-1]:
        total = float(times[-1]) + float(frames[-1].get("duration_time", 0))
    require(math.isfinite(total) and total > times[-1], "Duração final indisponível.")
    side = track["width"], track["height"]
    shape = tuple(max(4, round(192 * p / max(side))) for p in side)
    return times, total, shape


def plan_scenes(path, times):
    if path is None:
        return []
    plan = json.loads(path.read_text(encoding="utf8"))
    scenes, cursor, ids = [], 0, set()
    fps = float(Fraction(str(plan["fps"])))
    require(fps > 0 and np.max(np.abs(times * fps - np.arange(len(times)))) < .5,
            "Relógio do plano incompatível com o vídeo. Confira fps e versão.")
    for row in plan["scenes"]:
        sid, size = row["id"], row["frames"]
        require(isinstance(sid, str) and sid.strip() and sid not in ids, "IDs de cena ausentes ou repetidos.")
        require(type(size) is int and size > 0 and row.get("start", cursor) == cursor
                and row.get("end", cursor + size) == cursor + size, "Confira os limites de cena.")
        ids.add(sid)
        scenes.append(dict(id=sid, first=cursor, stop=cursor+size))
        cursor += size
    require(cursor == len(times), "Número de quadros incompatível com o plano.")
    return scenes


def sample(video, times, shape, stop):
    # Uma só passagem de imagem. Os pares usam os PTS de apresentação, inclusive em VFR.
    body = times[:stop]
    require(body[-1] <= 86400, "Divida montagens maiores que um dia em trechos.")
    target = np.arange(0, body[-1], STEP)
    right = np.minimum(stop-1, np.searchsorted(body, target))
    left = np.maximum(0, right-1)
    selected = np.unique(np.r_[np.where(target-body[left] <= body[right]-target, left, right), stop-1])
    wanted = iter(selected.tolist())
    current = next(wanted)
    w, h = shape
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file",
               "-noautorotate", "-i", str(video.resolve()), "-map", "0:V:0", "-frames:v", str(stop),
               "-vf", f"scale={w}:{h}:flags=bilinear", "-fps_mode", "passthrough",
               "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    history, rows = [], []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        try:
            for i in range(stop):
                raw = proc.stdout.read(w*h*3)
                require(len(raw) == w*h*3, f"Leitura incompleta no quadro {i}.")
                if i != current:
                    continue
                current = next(wanted, None)
                image = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.int16)
                t = float(times[i])
                if history and (t >= .15 or i == stop - 1):
                    before, old = min(history, key=lambda p: abs(times[p[0]] - (t-LAG)))
                    changed = np.any(np.abs(image-old) > 16, axis=2)
                    inner = changed[h//4:h-h//4, w//4:w-w//4]
                    edges = (changed.sum()-inner.sum()) / (changed.size-inner.size)
                    rows.append(dict(t=round(t, 6), frame=i, previous=before,
                                     start=round(float(times[before]), 6), area=round(float(changed.mean()), 6),
                                     center=round(float(inner.mean()), 6), edge=round(float(edges), 6)))
                history = [(j, im) for j, im in history if times[j] > t-.4]
                history.append((i, image))
            require(not proc.stdout.read(1) and proc.wait() == 0, "Falha de decodificação.")
        finally:
            if proc.poll() is None:
                proc.kill()
    return rows


def rhythm(rows, scenes, window):
    area, center, edge = (np.array([r[key] for r in rows]) for key in ("area", "center", "edge"))
    score = .72*area + .28*center
    quiet = (area < .035) & (center < .085)
    for scene in scenes:
        within = [k for k, r in enumerate(rows) if scene["first"] <= r["previous"] and r["frame"] < scene["stop"]]
        scene["activity"] = round(float(score[within].mean()), 6) if within else None

    def span(a, b):
        first, last = rows[a]["previous"], rows[b-1]["frame"]
        return dict(id=f"f{first}-{last}", first=first, last=last, start=rows[a]["start"], end=rows[b-1]["t"],
                    scenes=[s["id"] for s in scenes if first < s["stop"] and last >= s["first"]],
                    **{k: round(float(v[a:b].mean()), 6) for k, v in
                       (("area", area), ("center", center), ("edge", edge), ("activity", score))})

    holds = []
    idx = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    for start, end in idx.reshape(-1, 2):
        if rows[end-1]["t"] - rows[start]["start"] >= .9:
            holds.append(span(start, end))

    # Busque o fim por PTS, inclusive quando a cadência cai abaixo de 10 fps.
    begin = np.array([r["start"] for r in rows])
    finish = np.array([r["t"] for r in rows])
    count = max(1, np.searchsorted(begin, finish[-1] - window + STEP/2, side="right"))
    targets = begin[:count] + window
    after = np.minimum(np.searchsorted(finish, targets), len(rows) - 1)
    before = np.maximum(0, after-1)
    stops = 1 + np.where(abs(targets - finish[before]) <= abs(targets - finish[after]), before, after)
    starts = np.arange(count)
    stops = np.maximum(starts + 1, stops)
    integral = np.r_[0., np.cumsum(score)]
    weights = (integral[stops] - integral[starts]) / (stops-starts)

    def rank(high):
        choices = []
        for j in np.argsort(-weights if high else weights, kind="stable"):
            if (high and weights[j] < .05) or (not high and weights[j] >= .05):
                break
            if any(rows[j]["previous"] < p["last"] and rows[stops[j]-1]["frame"] > p["first"] for p in choices):
                continue
            choices.append(span(j, stops[j]))
            if len(choices) == 3:
                break
        return choices

    return dict(quiet_windows=rank(False), peak_windows=rank(True), holds=holds,
                mean_activity=round(float(score.mean()), 6),
                quiet_fraction=round(float(quiet.mean()), 6))


def music_info(path, duration, warnings):
    if not path:
        return None
    music = json.loads(path.read_text(encoding="utf8"))
    audio_duration = float(music["duration"])
    require(math.isfinite(audio_duration) and audio_duration > 0, "Duração musical inválida.")
    if abs(audio_duration - duration) > .10:
        warnings.append("Duração da música difere do corte. Use um stem alinhado desde zero. Sobreposição omitida.")
        return None
    confidence = float(music["confidence"])
    require(0 <= confidence <= 1, "Confiança musical fora da faixa.")
    data = dict(confidence=confidence, bpm=music.get("bpm"))
    for key in ("beats", "drops"):
        points = [float(t) for t in music.get(key, [])]
        require(all(0 <= t <= audio_duration+.001 for t in points) and all(a < b for a,b in zip(points, points[1:])),
                f"Tempos de {key} inválidos.")
        data[key] = points
    if confidence < .30:
        warnings.append("Pulso incerto. Batidas omitidas. Revise pela frase musical.")
        data["beats"] = []
    return data


def analyze(video, end_frame, plan, args):
    times, duration, shape = metadata(video)
    if end_frame is None:
        require(0 <= args.tail < duration, "Use uma cauda menor que o vídeo.")
        stop = int(np.searchsorted(times, duration-args.tail))
    else:
        stop = end_frame
    require(2 <= stop <= len(times), "O trecho útil precisa conter pelo menos dois quadros.")
    end = float(times[stop]) if stop < len(times) else duration
    scenes = plan_scenes(plan, times)
    rows = sample(video, times, shape, stop)
    warnings = []
    if end < args.window:
        warnings.append("Corpo menor que a janela. Resultados limitados ao trecho disponível.")
    if any(abs((r["t"]-r["start"])-LAG) > .075 for r in rows):
        warnings.append("Cadência irregular ou baixa. Consulte o intervalo real de cada par.")
    music = music_info(args.music, duration, warnings)
    return dict(source=video.name, duration=duration, frames=len(times), body_end=end, stop_frame=stop,
                preview=shape, samples=rows, scenes=scenes, warnings=warnings, music=music,
                **rhythm(rows, scenes, args.window))


def compare(a, b):
    second = {s["id"]: s for s in b["scenes"] if s["activity"] is not None}
    deltas = {s["id"]: round(second[s["id"]]["activity"] - s["activity"], 6)
              for s in a["scenes"] if s["activity"] is not None and s["id"] in second}
    return dict(delta_activity=round(b["mean_activity"] - a["mean_activity"], 6),
                delta_quiet_fraction=round(b["quiet_fraction"] - a["quiet_fraction"], 6), scene_deltas=deltas)


def html_report(report):
    parts = ["""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ritmo visual</title><style>
body{margin:4% auto;max-width:1000px;padding:0 5%;background:#f6f5ef;color:#172b2b;font:16px/1.5 system-ui}
h1,h2{line-height:1.15;letter-spacing:-.03em;overflow-wrap:anywhere}section{border-top:1px solid #8eadaa;margin-top:1.6em}
svg{background:#112c30;border-radius:10px;display:block;width:100%}table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse;white-space:nowrap}td,th{padding:8px;text-align:left;border-bottom:1px solid #cad6d1}
div{overflow:auto}b{color:#14645c}.warn{color:#85391f}small{font-size:14px}
</style><h1>Ritmo visual</h1><p>Revise as pausas procurando o tempo necessário para ler ou entender a resposta. Nos picos, confira o destino do olhar antes e depois da mudança.</p>"""]
    for film in report["films"]:
        end = film["body_end"]
        parts.append(f'<section><h2>{escape(film["source"])}</h2>'
                     f'<p>Corpo de {end:.2f} s · {film["quiet_fraction"]:.0%} de amostras com pouca mudança · '
                     f'{film["frames"]-film["stop_frame"]} quadros finais excluídos</p>')
        parts.extend(f'<p class="warn">{escape(w)}</p>' for w in film["warnings"])
        colors = {"area": "#edff80", "center": "#69d6ec", "edge": "#f8a171"}
        parts.append('<svg viewBox="0 0 940 200" role="img" aria-label="Atividade do quadro, centro e bordas no tempo">')
        for key, color in colors.items():
            points = " ".join(f'{20+900*r["t"]/end:.2f},{150-130*math.sqrt(r[key]):.2f}' for r in film["samples"])
            parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{points}"/>')
        if film["music"]:
            for key, color, height in (("beats", "#d4e4dd", 8), ("drops", "#f8a171", 22)):
                marks = "".join(f'M{20+900*t/end:.2f} 170v-{height}' for t in film["music"][key] if t < end)
                parts.append(f'<path stroke="{color}" stroke-width="2" d="{marks}"/>')
        for t in (0, end/4, end/2, 3*end/4, end):
            parts.append(f'<text x="{30+880*t/end}" y="192" text-anchor="middle" font-size="14" fill="white">{t:.1f}s</text>')
        parts.append('</svg><small>Amarelo · quadro &nbsp; Azul · centro &nbsp; Laranja · bordas. Escala em raiz quadrada para mostrar variações pequenas.</small>')
        if film["music"]:
            parts.append('<br><small>Marcas abaixo das curvas · batidas em branco e viradas de energia em laranja.</small>')
        parts.append('<div><table><tr><th>Revisão</th><th>Segundos</th><th>Quadros</th><th>Cenas</th><th>Quadro</th><th>Centro</th><th>Bordas</th></tr>')
        for group, label in (("quiet_windows","Pausa"), ("peak_windows","Pico"), ("holds","Baixa atividade")):
            for w in film[group]:
                ids = escape(" · ".join(w["scenes"])) or "—"
                parts.append(f'<tr><td><b>{label}</b></td><td>{w["start"]:.2f}–{w["end"]:.2f}</td>'
                             f'<td>{w["first"]}–{w["last"]}</td><td>{ids}</td>'
                             f'<td>{w["area"]:.1%}</td><td>{w["center"]:.1%}</td><td>{w["edge"]:.1%}</td></tr>')
        parts.append('</table></div></section>')
    if "comparison" in report:
        diff = report["comparison"]
        parts.append(f'<h2>Segunda versão em relação à primeira</h2><p>Variação da atividade média {100*diff["delta_activity"]:+.2f} p.p. · Variação da fração de amostras calmas {100*diff["delta_quiet_fraction"]:+.2f} p.p.</p>')
        parts.extend(f'<div>Cena {escape(sid)} · {100*value:+.2f} p.p. de atividade</div>' for sid,value in diff["scene_deltas"].items())
    parts.append('<p>Percentuais indicam a área média que mudou entre pares de quadros. Um corte, um flash e um movimento de câmera podem ter efeitos parecidos. Confira as imagens no original.</p></html>')
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--plan", type=Path, help="Mapa de cenas da mesma versão.")
    parser.add_argument("--music", type=Path, help="Mapa da trilha já alinhada, com origem em zero.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--tail", type=float, default=0, help="Segundos a excluir no fim de cada versão.")
    group.add_argument("--end-frame", type=int, help="Primeiro quadro excluído, base zero.")
    parser.add_argument("--window", type=float, default=1.4, help="Janela de revisão em segundos.")
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--compare-plan", type=Path)
    parser.add_argument("--compare-end-frame", type=int)
    parser.add_argument("--out", "-o", type=Path, required=True)
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    try:
        require(.4 <= args.window <= 30, "Janela de 0,4 a 30 segundos.")
        require(args.compare or (not args.compare_plan and args.compare_end_frame is None), "Informe --compare.")
        require(not (args.compare_end_frame is not None and args.tail), "Escolha cauda ou quadro final.")
        require(args.compare is None or (args.end_frame is None) == (args.compare_end_frame is None),
                "Ao excluir por quadro, informe --end-frame e --compare-end-frame.")
        targets = [args.out] + ([args.html] if args.html else [])
        require(len(set(p.resolve() for p in targets)) == len(targets) and
                all(p.parent.is_dir() and not (p.exists() or p.is_symlink()) for p in targets),
                "Escolha caminhos distintos e inéditos em pastas existentes.")
        films = [analyze(args.video, args.end_frame, args.plan, args)]
        report = dict(schema="pace/1", window=args.window, sample_step=STEP, lag=LAG, films=films)
        if args.compare:
            films.append(analyze(args.compare, args.compare_end_frame, args.compare_plan, args))
            report["comparison"] = compare(*films)
        payload = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
        with args.out.open("x", encoding="utf8") as f:
            print(payload, file=f)
        if args.html:
            with args.html.open("x", encoding="utf8") as f:
                print(html_report(report), file=f)
        for film in films:
            print(f'{film["source"]} · {len(film["samples"])} pares · {len(film["holds"])} trechos de baixa atividade')
            for warning in film["warnings"]:
                print(warning, file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, OverflowError, AttributeError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()

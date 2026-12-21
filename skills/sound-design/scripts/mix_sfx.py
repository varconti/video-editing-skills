#!/usr/bin/env python3
"""Monte uma prévia e pistas WAV 48 kHz/24 bits a partir de eventos da sequência."""
import argparse
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import wave

import numpy as np


RATE = 48000
STEP = RATE // 100  # blocos de 10 ms para a curva de redução
CEILING = -3.0
FULL_SCALE = 1 << 23
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(value, name, low=-math.inf, high=math.inf):
    check(type(value) in (int, float) and math.isfinite(value)
          and low <= value <= high, f"Valor inválido em {name}.")
    return float(value)


def peak(samples):
    return max(abs(float(samples.min(initial=0))), abs(float(samples.max(initial=0))))


def db(value):
    return round(20 * math.log10(value), 6) if value else None


def source(value):
    check(isinstance(value, (str, Path)) and Path(value).is_absolute(),
          "Use um caminho absoluto local para o áudio.")
    path = Path(value).resolve(strict=True)
    check(path.is_file(), f"Fonte de áudio inválida: {path.name}")
    return path


def decode(path, limit=None):
    # Ler só a primeira faixa. Não seguir protocolos de rede.
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
           "-i", str(path), "-map", "0:a:0", "-vn", "-sn", "-dn"]
    if limit:
        cmd += ["-t", str((limit + RATE) / RATE)]
    cmd += ["-ac", "2", "-ar", str(RATE), "-f", "f32le", "pipe:1"]
    data = np.frombuffer(subprocess.check_output(cmd), dtype="<f4").reshape(-1, 2)
    check(len(data) and np.isfinite(data).all(), f"Áudio vazio ou inválido: {path.name}")
    return data


def verified(path, digest):
    with path.open("rb") as handle:
        actual = hashlib.file_digest(handle, "sha256").hexdigest()
    check(actual == digest, f"SHA-256 divergente. Reindexe {path.name}.")
    return decode(path)


def activity(data):
    """Detector de energia em pista isolada. Não tenta separar fala da mix."""
    count = math.ceil(len(data) / STEP)
    rms = np.zeros(count, dtype=np.float32)
    for k in range(0, count, 1000):
        chunk = data[k*STEP:(k+1000)*STEP]
        extra = (-len(chunk)) % STEP
        if extra:
            chunk = np.pad(chunk, ((0, extra), (0, 0)))
        blocks = chunk.reshape(-1, STEP * 2)
        rms[k:k+len(blocks)] = np.sqrt(np.mean(blocks * blocks, axis=1))
    # Piso de -55 dBFS, máximo a -33 dBFS, ataque suavizado e volta em ~250 ms.
    curve = np.clip((20 * np.log10(np.maximum(rms, 1e-9)) + 55) / 22, 0, 1)
    for i in range(1, count):
        curve[i] = max(curve[i], curve[i-1] * 0.9)
    for i in range(count-2, -1, -1):
        curve[i] = max(curve[i], curve[i+1] * 0.45)
    return curve


def reduce_gain(data, start, reduction):
    # Interpolar à taxa do áudio. Não adiciona ruído às pausas.
    x = np.arange(len(reduction)) * STEP + STEP // 2
    for i in range(0, len(data), RATE * 10):
        part = data[i:i+RATE*10]
        vals = np.interp(np.arange(start+i, start+i+len(part)), x, reduction)
        part *= np.power(10, -vals[:, None] / 20)


def edges(data, left, right, protect):
    # Só aplicar fades onde houve corte. Jamais apagar o ataque ou o pico alinhado.
    if left:
        n = min(192, max(0, min(protect)))
        if n:
            data[:n] *= np.linspace(0, 1, n+1)[:-1, None]
    if right:
        n = min(576, max(0, len(data)-1-max(protect)))
        if n:
            data[-n:] *= np.linspace(1, 0, n+1)[1:, None]


def bed(path, length):
    clip = decode(source(path), length)
    full = np.zeros((length, 2), np.float32)
    full[:len(clip)] = clip[:length]
    edges(full, False, len(clip) > length, [0])
    return full


def prepare(item, at, length, load, reduction):
    check(isinstance(item, dict), "Camada inválida.")
    meta = {k: item.get(k) for k in ("id", "event", "role", "frame", "anchor", "sha256")}
    for key in ("id", "event", "role", "anchor", "sha256"):
        check(isinstance(meta[key], str) and meta[key].strip(), f"Falta {key} na camada.")
    event = meta["event"]
    frame = at(meta["frame"])
    target = frame + round(number(item.get("offset_ms", 0), "offset_ms") * RATE / 1000)
    anchor = meta["anchor"]
    check(anchor in ("attack", "start", "peak", "end"), f"Âncora inválida em {event}.")
    check(0 <= target < length or (anchor == "end" and target == length)
          or (anchor == "start" and target < 0),
          f"Âncora fora da sequência em {event}.")
    minimum = 0
    confirm = {"confirm", "confirmation", "success", "confirmação", "confirmacao", "sucesso"}
    if "confirmed_frame" in item or any(str(item.get(k)).strip().casefold() in confirm for k in ("role", "kind")):
        confirmed = item.get("confirmed_frame", item["frame"])
        minimum = at(confirmed)
        check(target >= minimum, f"Confirmação antecipada em {event}.")
        meta["confirmed_frame"] = confirmed
    pan = number(item.get("pan", 0), "pan", -1, 1)
    level = number(item.get("level_db"), "level_db", -120, 0)
    duration = number(item.get("duration"), "duration", 0)
    check(duration > 0, f"Duração inválida em {event}.")
    check(re.fullmatch(r"[0-9a-f]{64}", meta["sha256"]), f"SHA-256 inválido em {event}.")
    path = source(item.get("path"))
    audio = load(path, meta["sha256"])
    seconds = len(audio) / RATE
    check(abs(seconds-duration) <= max(0.15, duration*0.001),
          f"Duração divergente. Confira o índice de {path.name}.")
    markers = {"start": 0, "end": len(audio)}
    for key, field in (("attack", "attack"), ("peak", "peak_time")):
        point = round(number(item.get(field), field, 0, duration) * RATE)
        check(point <= len(audio), f"{field} fora do áudio em {event}.")
        markers[key] = min(point, len(audio)-1)
    zero = target - markers[anchor]
    start = max(minimum, zero)
    stop = min(length, zero + len(audio))
    if item.get("trim_ms") is not None:
        check(anchor in ("attack", "start"), "Recorte exige âncora de início ou ataque.")
        trim_ms = number(item["trim_ms"], "trim_ms", 0.1, 600000)
        stop = min(stop, target + round(trim_ms * RATE / 1000))
        meta["trim_ms"] = trim_ms
    check(start < stop, f"Sem material utilizável em {event}.")
    first, last = start-zero, stop-zero
    data = audio[first:last].copy()
    if pan:
        # Balance estéreo. Centro preserva a imagem original.
        data[:, 0 if pan > 0 else 1] *= 0 if abs(pan) == 1 else math.cos(abs(pan)*math.pi/2)
    protect = [markers[k]-first for k in ("attack", "peak", anchor)
               if first <= markers[k] < last]
    edges(data, first > 0, last < len(audio), protect or [len(data)//2])
    amplitude = peak(data)
    check(amplitude > 1e-9, f"Camada silenciosa em {event}. Confira o corte e o balanço.")
    # Evitar amplificar uma cauda isolada após o corte do transiente principal.
    ref = amplitude if first <= markers["peak"] < last else max(peak(audio), amplitude)
    gain = 10 ** (level/20) / ref
    data *= gain
    reduce_gain(data, start, reduction)
    meta.update(path=str(path), level_db=level, pan=pan, offset_ms=item.get("offset_ms", 0),
                frame_sample=frame, anchor_sample=target, source_anchor_sample=markers[anchor],
                source_start_sample=first, source_end_sample=last, start_sample=start,
                end_sample=stop, gain_before_duck_db=db(gain))
    return data, meta


def write_pcm(path, values):
    check(peak(values) < FULL_SCALE, "Pico acima do limite do arquivo.")
    with path.open("xb") as raw, wave.open(raw, "wb") as out:
        out.setparams((2, 3, RATE, len(values), "NONE", "not compressed"))
        for i in range(0, len(values), RATE*10):
            data = np.asarray(values[i:i+RATE*10], dtype="<i4")
            out.writeframesraw(data.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())


def render(plan, out_dir):
    """Intervalos [start_sample, end_sample), relativos ao início da sequência."""
    out = Path(out_dir)
    if out.exists() or out.is_symlink():
        raise FileExistsError(f"Escolha uma pasta nova para preservar {out}.")
    check(isinstance(plan, dict) and isinstance(plan.get("layers"), list), "Plano sem lista layers.")
    frames = plan.get("frames")
    fps = Fraction(str(plan.get("fps")))
    check(fps > 0 and type(frames) is int and frames > 0, "FPS ou duração inválidos.")
    padded = plan.get("pad_layers", False)
    check(type(padded) is bool, "pad_layers deve ser booleano.")
    length = math.ceil(frames * RATE / fps)
    check(length * 6 < 2**32 - 44, "A sequência excede o limite de WAV. Divida em partes.")

    def at(frame):
        check(type(frame) is int and 0 <= frame < frames, "Evento fora da sequência.")
        return math.ceil(frame * RATE / fps)

    beds = {k: bed(plan[k], length) for k in ("voice", "music") if plan.get(k) is not None}
    empty = np.zeros(math.ceil(length/STEP), np.float32)
    voice = activity(beds["voice"]) if "voice" in beds else empty
    music = activity(beds["music"]) if "music" in beds else empty
    if "music" in beds:
        reduce_gain(beds["music"], 0, 8 * voice)
    reduction = 7 * voice + 2 * music
    load = lru_cache(maxsize=4)(verified)
    parts = [prepare(layer, at, length, load, reduction) for layer in plan["layers"]]
    load.cache_clear()
    total = np.zeros((length, 2), np.float32)
    maximum = 0.0
    for data, meta in parts:
        total[meta["start_sample"]:meta["end_sample"]] += data
        maximum = max(maximum, peak(data))
    maximum = max(maximum, peak(total))
    for data in beds.values():
        total += data
        maximum = max(maximum, peak(data))
    maximum = max(maximum, peak(total))
    del total
    # Uma reserva mínima cobre o arredondamento independente das pistas em 24 bits.
    budget = 10 ** (CEILING / 20) - (len(parts) + len(beds) + 2) / FULL_SCALE
    gain = min(1.0, budget / maximum) if maximum else 1.0

    def pcm(data):
        return np.rint(data * (FULL_SCALE * gain)).astype("<i4")

    report = dict(fps=str(fps), frames=frames, sample_rate=RATE, samples=length, bits=24,
                  channels=2, pad_layers=padded, ceiling_db=CEILING, global_gain_db=db(gain),
                  review="review.wav", sfx="sfx.wav", layers=[])
    out.mkdir(parents=True, exist_ok=False)
    (out / "layers").mkdir()
    summed = np.zeros((length, 2), "<i4")
    for idx, (data, meta) in enumerate(parts, 1):
        signal = pcm(data)
        start, stop = meta["start_sample"], meta["end_sample"]
        summed[start:stop] += signal
        meta.update(file=f"layers/{idx:04d}.wav", insert_sample=0 if padded else start,
                    peak_db=db(peak(signal)/FULL_SCALE),
                    peak_sample=start + int(np.argmax(np.abs(signal)))//2)
        if padded:
            signal = np.pad(signal, ((start, length-stop), (0, 0)))
        write_pcm(out / meta["file"], signal)
        report["layers"].append(meta)
    report["sfx_peak_db"] = db(peak(summed)/FULL_SCALE)
    write_pcm(out / report["sfx"], summed)
    for key, data in beds.items():
        values = pcm(data)
        summed += values
        report[key] = f"{key}.wav"
        write_pcm(out / report[key], values)
    report["mix_peak_db"] = db(peak(summed)/FULL_SCALE)
    write_pcm(out / report["review"], summed)
    with (out / "report.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pad-layers", action="store_true", help="Todas as pistas alinhadas no zero")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.pad_layers:
            plan["pad_layers"] = True
        report = render(plan, args.out)
    except (ValueError, TypeError, OSError, ZeroDivisionError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(out=str(args.out), samples=report["samples"], layers=len(report["layers"]),
                          mix_peak_db=report["mix_peak_db"]), ensure_ascii=False))


if __name__ == "__main__":
    main()

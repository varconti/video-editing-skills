"""Monte uma proposta de efeitos nos quadros da montagem, sem tocar na mídia."""
from fractions import Fraction
import json
import math
import re
from pathlib import Path
import runpy


# Valores iniciais de audição. A mixagem ainda considera as outras pistas.
# Consulta, ponto de sincronismo, pico desejado, duração máxima, antecipação em ms.
INTENTS = {
    "click": ("mouse click curto", "attack", -24, 2, 0),
    "typing": ("keyboard single key quick", "attack", -29, 0.6, 0),
    "confirm": ("notificação suave curta", "attack", -22, 2.5, 0),
    "whoosh": ("whoosh curto de ar sem fogo", "peak", -27, 2.5, 0),
    "impact": ("impacto", "attack", -19, 3.5, 0),
    "anticipation": ("riser", "end", -27, 6, 0),
    "ambience": ("ambiente", "start", -36, None, -120),
    "texture": ("textura", "start", -32, None, 0),
    "custom": ("", "attack", -25, None, 0),
}
SUCCESS = {"confirm", "confirmation", "success", "confirmação", "confirmacao", "sucesso"}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _string(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _json(data):
    if isinstance(data, (str, Path)):
        return json.loads(Path(data).read_text(encoding="utf-8"))
    return data


def _video_tool(name):
    # Apenas módulos locais conhecidos. O JSON de projeto nunca escolhe um script.
    directory = Path(__file__).resolve().parents[2] / "video-production-workflow" / "scripts"
    return runpy.run_path(str(directory / (name + ".py")))


def _timeline(spec):
    film = _json(spec.get("film", {}))
    _require(isinstance(film, dict), "Informe um mapa de filme válido.")
    if "scenes" in film:
        # Recalcular a partir dos cues locais evita reutilizar um cueMap desatualizado.
        film = _video_tool("film")["build"](film)
    fps = Fraction(str(film.get("fps", spec.get("fps"))))
    frames = film.get("frames", spec.get("frames"))
    _require(fps > 0 and type(frames) is int and frames > 0, "Confira fps e frames.")
    _require(Fraction(str(spec.get("fps", fps))) == fps and spec.get("frames", frames) == frames,
             "Base de tempo diferente da montagem.")
    out = dict(fps=str(fps), frames=frames, layers=[], skipped=[])
    for name in ("voice", "music"):
        if spec.get(name):
            _require(Path(spec[name]).is_absolute(), "Use o caminho absoluto de " + name)
            out[name] = str(spec[name])
    if "pad_layers" in spec:
        _require(type(spec["pad_layers"]) is bool, "pad_layers precisa ser booleano.")
        out["pad_layers"] = spec["pad_layers"]
    return out, film.get("cueMap", {})


def _motion_peak(raw, frames):
    """Use o fim do intervalo de maior velocidade da trajetória projetada."""
    motion = _json(raw)
    if isinstance(motion, list):
        motion = _video_tool("spacing")["measure"](motion)
    steps = motion.get("passos") if isinstance(motion, dict) else None
    _require(isinstance(steps, list) and steps, "Use pontos consecutivos ou a medição de spacing.py.")
    last = None
    for step in steps:
        frame, speed = step["quadro"], step["px_por_quadro"]
        _require(type(frame) is int and 0 < frame < frames and (last is None or frame == last + 1)
                 and _number(speed) and speed >= 0, "Confira os intervalos de movimento.")
        last = frame
    peak = max(steps, key=lambda s: s["px_por_quadro"])
    return peak["quadro"] if peak["px_por_quadro"] > 0 else None


def _events(spec, plan, cues):
    events = spec.get("events")
    if events is None:
        # Um cue apenas visual, sem decisão de som, não dispara um efeito.
        events = [dict(cue["sfx"], cue=name) for name, cue in cues.items()
                  if isinstance(cue.get("sfx"), dict)]
    _require(isinstance(events, list), "Informe uma lista de eventos.")
    ids, pending = set(), []
    for e in events:
        _require(isinstance(e, dict), "Evento inválido.")
        name = e.get("id", e.get("cue"))
        _require(_string(name) and name not in ids, "Use um ID único por evento.")
        ids.add(name)
        priority, enabled = e.get("priority", "primary"), e.get("enabled")
        _require(priority in ("primary", "secondary") and (enabled is None or type(enabled) is bool),
                 "Confira priority e enabled.")
        if e.get("kind") == "silence" or enabled is False or (priority == "secondary" and not enabled):
            plan["skipped"].append(dict(event=name, reason="silence" if priority == "primary" else "secondary"))
            continue
        cue = {}
        if "cue" in e:
            _require(_string(e["cue"]) and e["cue"] in cues, f"Cue ausente em {name}.")
            cue = cues[e["cue"]]
            _require("frame" not in e or e["frame"] == cue["at"], f"Quadro divergente do cue em {name}.")
            _require("confirmedAt" not in e or e["confirmedAt"] == cue.get("confirmedAt"),
                     f"Confira a origem de confirmedAt em {name}.")
        kind = e.get("kind", "whoosh" if "motion" in e else "custom")
        _require(kind in INTENTS, f"Tipo de evento desconhecido em {name}.")
        frame = cue.get("at", e.get("frame"))
        if "motion" in e:
            _require(kind == "whoosh", f"Use motion no gesto de passagem de ar em {name}.")
            frame = _motion_peak(e["motion"], plan["frames"])
            if frame is None:
                plan["skipped"].append(dict(event=name, reason="stationary"))
                continue
            _require("frame" not in e or e["frame"]==frame, f"Pico de movimento diverge de frame em {name}.")
            if cue:
                _require(cue.get("in",cue["at"]) <= frame < cue.get("out",cue["at"]+1),
                         f"Pico de movimento fora da janela global do cue em {name}.")
        _require(type(frame) is int and 0 <= frame < plan["frames"], f"Quadro inválido em {name}.")
        parts = e.get("layers", [{}])
        _require(isinstance(parts, list) and parts, f"Camadas ausentes em {name}.")
        for order, part in enumerate(parts):
            _require(isinstance(part, dict), f"Camada inválida em {name}.")
            if part.get("enabled", True) is False or part.get("kind") == "silence":
                plan["skipped"].append(dict(event=name, layer=order, reason="silence"))
                continue
            if any(k in part for k in ("frame", "cue", "motion", "confirmedAt", "basis")):
                raise ValueError(f"Defina sincronismo no evento {name} e offset_ms na camada.")
            settings = {**e, **part}
            if "query" in part and "asset_id" not in part:
                settings.pop("asset_id", None)
            subtype = part.get("kind", kind)
            _require(subtype in INTENTS, f"Tipo de camada desconhecido em {name}.")
            role = settings.get("role", subtype)
            _require(_string(role), f"Função da camada ausente em {name}.")
            confirm = None
            success=re.search(r"\b(?:confirma(?:ç|c)(?:ã|a)o|confirmad[oa]|sucesso|deu certo|confirm(?:ed|ation)?|succe(?:ss|eded)|order complete)\b", str(settings.get("query","")), re.I)
            if "confirm" in (kind, subtype) or role.strip().casefold() in SUCCESS or success:
                confirm = cue.get("confirmedAt", e.get("confirmedAt"))
                basis = cue.get("basis", e.get("basis"))
                if (type(confirm) is not int or not 0 <= confirm <= frame or not _string(basis)
                        or basis.strip().casefold() in {"?", "pending", "tbd", "pendente", "unknown"}):
                    plan["skipped"].append(dict(event=name, layer=order, reason="unverified_confirmation"))
                    continue
            pending.append((frame, name, subtype, role, order, confirm, settings))
    return sorted(pending, key=lambda item: item[0])


def build_plan(spec, rows, rank, recent=(), prefer=(), *, explicit_motion=False):
    """Monte camadas em quadros globais. A CLI exige intenção sonora no movimento.
    Chamadas Python antigas conservam a inferência de whoosh para refazer projetos.
    """
    plan, cues = _timeline(spec)
    items = {r["id"]: r for r in rows}
    cooldown = spec.get("cooldown", 4)
    _require(type(cooldown) is int and cooldown >= 0, "Use cooldown inteiro não negativo.")
    _require(isinstance(spec.get("exclude", []), (tuple, list)), "Use uma lista de IDs em exclude.")
    excluded = set(spec.get("exclude", []))
    history = list(recent)
    # Evite repetir duas cópias da mesma gravação em pastas ou pacotes distintos.
    copies = {}
    for row in rows:
        copies.setdefault(row["sha256"], set()).add(row["id"])
    def aliases(ids):
        return {key for i in ids if i in items for key in copies[items[i]["sha256"]]}
    blocked = aliases(excluded)
    for frame, name, kind, role, order, confirm, settings in _events(spec, plan, cues):
        # Trajetória é evidência de sincronismo. Só buscar som após escolha editorial.
        if (explicit_motion and "motion" in settings
                and all(settings.get(key) is None for key in ("kind", "query", "asset_id"))):
            plan["skipped"].append(dict(event=name, layer=order, reason="motion_only"))
            continue
        default, sync, gain, cap, lead = INTENTS[kind]
        anchor = settings.get("anchor", sync)
        level = settings.get("level_db", gain - min(12, order * 6))
        if lead < 0:
            lead = max(lead, -float(1000 * frame / Fraction(plan["fps"])))
        offset, pan = settings.get("offset_ms", lead), settings.get("pan", 0)
        _require(anchor in ("attack", "peak", "start", "end") and _number(level) and -120 <= level <= 0
                 and _number(offset) and _number(pan) and -1 <= pan <= 1, f"Confira mixagem de {name}.")
        if confirm is not None and (anchor not in ("attack", "start") or offset < 0):
            raise ValueError(f"Não antecipe a confirmação de {name}.")
        # As tomadas de botão mantido trazem a soltura cerca de um segundo depois.
        trim = settings.get("trim_ms", 180 if kind == "click" and anchor in ("attack","start") else None)
        if trim is not None:
            _require(_number(trim) and 0.1 <= trim < 600000 and anchor in ("attack", "start"),
                     f"Use trim_ms positivo com attack ou start em {name}.")
        if frame == 0 and offset == 0 and anchor == "end":
            plan["skipped"].append(dict(event=name, layer=order, reason="no_preroll"))
            continue
        explicit = settings.get("asset_id")
        query = settings.get("query", default)
        cap = settings.get("max_duration", cap)
        _require(cap is None or (_number(cap) and cap > 0), f"Confira max_duration em {name}.")
        if explicit is not None:
            _require(_string(explicit) and explicit in items and explicit not in blocked,
                     f"Efeito ausente ou bloqueado em {name}.")
            selected = items[explicit]
        else:
            _require(_string(query), f"Informe query ou asset_id em {name}.")
            avoid = blocked | (aliases(history[-cooldown:]) if cooldown else set())
            matches = rank(rows, query, limit=1, exclude=sorted(avoid), recent=history[-20:],
                           prefer=prefer, max_duration=cap)
            if not matches:
                plan["skipped"].append(dict(event=name, layer=order, reason="no_match", query=query))
                continue
            selected = items[matches[0]["id"]]
            _require(selected["id"] not in avoid, "O seletor retornou uma gravação bloqueada.")
        history.append(selected["id"])
        layer = {k:selected[k] for k in ("id", "path", "sha256", "attack", "peak_time", "duration")}
        layer.update(event=name, frame=frame, anchor=anchor, level_db=level, offset_ms=offset,
                     pan=pan, role=role)
        if confirm is not None:
            layer["confirmed_frame"] = confirm
        if trim is not None:
            layer["trim_ms"] = trim
        plan["layers"].append(layer)
    return plan

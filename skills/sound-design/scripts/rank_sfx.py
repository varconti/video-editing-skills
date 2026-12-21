"""Busca PT/EN por conceitos, famílias sonoras e medidas. Não executa rede nem lê mídia."""
from functools import lru_cache
import re
import unicodedata


# Cada linha reúne expressões equivalentes na busca e nos metadados.
_VOCAB = """
mouse magic trackball pointer ponteiro cursor
click clicks clique cliques clicar pressionar
scroll rolagem rolar roda wheel
keyboard teclado teclados tecla teclas key keys
typing type digitar digitando digitacao
single individual simples unica unico isolada isolado singles
double duplo dupla duplos
multi multiple multiplo multiplas sequencia sequence
touch touchscreen tap toque phone smartphone celular
switch switches interruptor botao button toggle
ui ux interface tela aplicativo painel janela modal card cartao
notification notifications notificacao notificacoes confirmacao confirmar sucesso success feedback alerta aviso alert ding ping
bell sineta sino chime chimes sininho campainha
pop pops bolha plop
glitch glitches digital falha interferencia glitchy stutter static estatica distorcao corrompido
electric electricity eletrico eletrica zap eletricidade
robot robotic robo robotico
mechanical mecanico mecanica maquina machine piston pistons
gear gears engrenagem engrenagens cranks ratchet
impact impacts impacto impactos hit hits pancada batida ataque golpe soco slam slams punch thump colisao
boom booms explosao explosivo blast explosion
drop drops queda subdrop despencar
bass grave graves sub subgrave subgraves low profundo profunda deep graves
riser risers subida ascendente ascensao crescente subir suspensao build buildup rising crescendo ascend tensao tension antecipacao swell
reverse reverso invertido voltar rewind
whoosh whooshes woosh wooshes swoosh swooshes swish swishes swhooshing swishing swooshing sopro passagem passar deslize swipe deslizar desliza varredura pan zoom flyby deslocamento voando voo
transition transitions transicao transicoes
air ar aereo aerea airy brisa breeze vento wind windy ventania
slowmo slowmotion desacelerar desaceleracao ramp decelerate
spin girar giro rodar rotacao
doppler
ambience ambientes ambiente ambiencia atmosferico atmosferica atmosfera cama atmos atmo ambient ambiance atmospheres atmosphere atmospheric fundo background roomtone
drone drones undertone undertones sustentado
city cidade urbano urbana ruas rua street streets
crowd multidao plateia publico torcida audience stadium estadio
applause aplausos aplauso palmas ovacao clapping aplaude aplaudindo applauds cheering
water agua waterfall rio river cachoeira liquido liquidos liquid liquids splash splashes gota gotas
beach praia oceano mar waves ondas
rain chuva tempestade thunder thunderstorm
bird birds passaro passaros passarinho birdsong
fire fogo firewood fogueira
steps footsteps footstep passos passo pegadas pisada caminhada andar
foley objetos objeto manuseio handling
paper papel folhas folha jornal newspaper livro book books page pages pagina paginas caderno notes
flip folhear virada virar virando turn folheando
tear rip rasgar rasgando rasgo rasgado
pen caneta lapis pencil writing escrever escrita scribble rabisco
glass vidro
wood madeira wooden
metal metalico metalica metallic steel aco
sand areia pedra pedras rock boulder pebbles
motor engine carro corrida car race vehicle
camera fotografia foto photograph fotografica
shutter obturador disparo fotografar
flash flashbulb
clock relogio ticking tick
music musica trilha melody melodia musical
piano
strings cordas
percussion percussao ritmo rhythm
synth sintetizador sintetico sintetica
cinematic cinema cinematografico cinematografica epico epica epic trailer trailers trailerhits
soft softest quiet suave sutis sutil delicado delicada leve macio macia discreto discreta baixo baixa tranquilo minimalista subtle gentle light restrained
hard heavy peso forte intensa intenso pesado pesada dramatico agressivo agressiva aggressive powerful punchy intense highenergy impactante brutal
short curto curta curtos curtas rapido rapida rapidinho veloz fast swift quick breve seco seca dry instantaneo
long longo longa lento lenta demorado slow arrastado sustentada
bright agudo aguda agudos brilhante cristalino sharp claro
dark escuro escura abafado abafada abafados fechado muffled
clean limpo limpa nitido
noisy sujo suja ruido noise aspero distorcido distorcao distortion crunch gritty
organic organico organica natural
texture textura texturas textures
"""
_LEX = {}
for line in _VOCAB.strip().splitlines():
    key, *aliases = line.split()
    for word in (key, *aliases):
        _LEX.setdefault(word, set()).add(key)

_SUBJECTS = set("""mouse scroll keyboard touch notification bell pop glitch electric robot
gear impact boom drop riser reverse whoosh slowmo spin doppler ambience drone city crowd
applause water beach rain bird fire steps paper flip tear pen glass wood sand motor camera
shutter flash clock music piano strings percussion synth""".split())
_PROPS = set("bass soft hard short long bright dark noisy clean".split())
_STOP = set("som sons sound sounds efeito efeitos effect effects fx sfx ouvir audio video para uma com pra cena logo marca abertura final corte reveal entrada de do da e a o no na um em the for and on with of to in it by from through".split())


def _words(txt):
    txt = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(txt))
    txt = unicodedata.normalize("NFKD", txt.casefold()).encode("ascii", "ignore").decode()
    return re.findall("[a-z]+", txt)


def _tags(words):
    labels = set()
    for word in words:
        labels.update(_LEX.get(word, ()))
    if {"slow", "motion"} <= set(words):
        labels.add("slowmo")
    return labels


def _intent(query):
    text = " ".join(_words(query))
    if re.search(r"\b(silencio|silence|mute|muted|nenhum som|sem (som|efeitos?|sfx|audio)|no (sound|sfx))\b", text):
        return None
    pos, neg = set(), set()
    for phrase in re.split("[,.;]+", str(query)):
        exclude = False
        for word in _words(phrase):
            if word in {"sem", "evitar", "exceto", "nao", "without", "avoid", "not", "excluding"}:
                exclude = True
            elif word in {"mas", "com", "with", "but"}:
                exclude = False
            else:
                (neg if exclude else pos).add(word)
    want, ban = _tags(pos), _tags(neg)
    if "typing" in ban:
        ban.add("keyboard")
    if "typing" in want and "touch" not in want:
        want.add("keyboard")
    if "mouse" in want and "scroll" not in want:
        want.add("click")
    if "ui" in want and "click" in want and not want & {"keyboard", "touch", "switch"}:
        want.add("mouse")
    if want & _SUBJECTS and not (want - ban) & _SUBJECTS:
        return None
    want -= ban
    unknown = pos - _STOP - _LEX.keys()
    if not want and not unknown:
        return None
    return want, ban, unknown


@lru_cache(maxsize=8192)
def _profile(path, text):
    name = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    words = set(_words(text)) | set(_words(name))
    tags = _tags(words)
    main = _tags(_words(name))
    if "preview" in words or "silence" in words:
        return None
    # The shared UCS category "COMPUTERS-KEYBOARD & MOUSE" describes two sources.
    if "mouse" in main and "keyboard" not in main:
        tags.difference_update({"keyboard", "typing"})
    elif "keyboard" in main or "typing" in main:
        tags.discard("mouse")
    if "keyboard" in tags and not ({"desk", "sliding"} & words):
        tags.update(("typing","click"))
    if "paper" in tags:
        tags.difference_update({"flip", "tear"} - main)
    if {"mouse", "click"} <= tags or "touch" in tags or "notification" in tags:
        tags.add("ui")
    if "impact" in tags or "boom" in tags or "drop" in tags and "bass" in tags:
        tags.update(("cinematic", "impact"))
    if "whoosh" in tags:
        tags.add("air")
    if tags & {"whoosh", "reverse", "riser", "slowmo"}:
        tags.add("transition")
    elif "transition" in tags and "transition" not in main:
        tags.discard("transition")
    if "riser" in tags or "slowmo" in tags or "drone" in tags:
        tags.add("cinematic")
    if tags & {"bell", "pop"} and not tags & {"ambience", "impact"}:
        tags.add("notification")
    if "applause" in tags:
        tags.add("crowd")
    if tags & {"paper", "pen", "wood", "steps", "gear", "mechanical", "shutter", "glass", "switch"}:
        tags.add("foley")
    if tags & {"piano", "strings", "percussion", "synth"}:
        tags.add("music")
    if "textures" in words or "noise" in words or "drone" in tags:
        tags.add("texture")
    if "gear" in tags and "wind" in words:  # wind a gear != wind in the air
        tags.discard("air")
    if "mouse" in tags and "double" not in tags:
        tags.add("single")
    # Collapse pack prefixes, take numbers and alternate renders for a mild family penalty.
    family = re.sub(r"^(ds|an|sp|tb|sl|ut|ml|bp|st|ar)\s+(?=\d)", "", name.casefold())
    family = " ".join(_words(family))
    return tags, main, words, family


def _clamp(v):
    return max(0., min(1., v))


def _acoustic(row, want):
    duration = float(row["duration"])
    punch = _clamp((row["rms_db"] + 42) / 28) * .65 + _clamp((row["peak_db"] + 22) / 22) * .35
    bright = .55 * _clamp(row["centroid"] / 4500) + .45 * _clamp(3 * row["treble"])
    quick = .7 / (1 + duration * 2) + .3 / (1 + 12 * row["attack"])
    low = .75 * _clamp(2 * row["bass"]) + .25 * (1 - bright)
    attrs = dict(soft=1-punch, hard=punch, short=quick, long=1-quick,
                 bass=low, bright=bright, dark=1-bright)
    if "air" in want and "dark" not in want:
        attrs["air"] = .5 * (1-low) + .5 * bright
    if "riser" in want:
        attrs["riser"] = _clamp(row["peak_time"] / duration)
    if "click" in want and "long" not in want:
        attrs["click"] = 1 / (1 + 6 * row["attack"] + duration)
    return {k: v for k, v in attrs.items() if k in want}


def rank(rows, query, limit=5, exclude=(), recent=(), prefer=(), max_duration=None):
    """Rank immutable clip dicts. An empty list signals silence or no safe match."""
    intent = _intent(query)
    if intent is None or limit <= 0:
        return []
    want, ban, unknown = intent
    heads = want & _SUBJECTS
    if not heads:
        heads = want - _PROPS
    exact = want & {"keyboard", "mouse", "double", "scroll", "typing"}
    if "keyboard" in want and "touch" not in want:
        exact.add("typing")
        exact.update(want & {"multi", "single", "mechanical"})
    if "ambience" in want:
        exact.add("ambience")
    if "click" in want and "keyboard" not in want:
        exact.add("click")
    if "click" in want and not want & {"keyboard", "typing", "touch"}:
        ban = ban | {"typing"}
    if "mouse" in want and not want & {"double", "scroll"}:
        ban = ban | {"double", "scroll"}
    excluded, used, liked = set(exclude), set(recent), set(prefer)
    blocked, repeat, family_used = set(), set(), set()
    pool = []
    for r in rows:
        if not r or r.get("error") or "duration" not in r:
            continue
        profile = _profile(r["path"], r["text"])
        if profile is None:
            continue
        digest = r.get("sha256") or r["id"]
        if r["id"] in excluded:
            blocked.add(digest)
        if r["id"] in used:
            repeat.add(digest)
            family_used.add(profile[3])
        pool.append((r, digest, profile))
    candidates = []
    for row, digest, (tags, main, words, family) in pool:
        if (digest in blocked or tags & ban or not exact <= tags or not row["duration"] > 0
                or not row["peak_db"] > -85 or max_duration is not None and row["duration"] > max_duration):
            continue
        matches = tags & want
        literals = unknown & words
        if heads and not heads & matches or not heads and unknown and len(literals) < len(unknown) * .6:
            continue
        if not (matches or literals or want & _PROPS):
            continue
        if len(heads) > 1 and not ((heads - {"music", "ambience", "impact", "notification"}) <= tags):
            continue
        acoustic = _acoustic(row, want)
        score = (10 * len(matches - _PROPS) + 5 * len(main & want) +
                 3 * len(matches & _PROPS) + 7 * len(literals) + 8 * sum(acoustic.values()))
        if "click" in want and "mouse" in tags:
            score += 13
        if "double" in tags and "double" not in want:
            score -= 7
        if "keyboard" in want and "multi" in tags and "multi" not in want:
            score -= 5
        if "notification" in want and "notification" in main:
            score += 14
        reasons = sorted(matches | literals)
        if acoustic:
            reasons.append("acústica: " + ", ".join(sorted(acoustic)))
        if row["id"] in liked:
            score += 5
            reasons.append("preferido")
        if family in family_used:
            score -= 4
            reasons.append("família recente")
        if digest in repeat:
            score -= 40
            reasons.append("uso recente")
        if row["path"].lower().endswith(".wav"):
            score += .1
        hit = dict(row, score=round(score, 4), reasons=reasons)
        candidates.append((hit, digest, family))
    candidates.sort(key=lambda x: (-x[0]["score"], x[0]["path"]))
    selected, seen, families = [], set(), set()
    # Diversify close alternatives, retaining distinct takes when only one family exists.
    while len(selected) < limit and candidates:
        best = max(candidates, key=lambda x: x[0]["score"] - (2 if x[2] in families else 0))
        selected.append(best[0])
        seen.add(best[1])
        families.add(best[2])
        candidates = [x for x in candidates if x[1] not in seen]
    return sorted(selected, key=lambda r: -r["score"])

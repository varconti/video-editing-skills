"""Mapeamento local opcional de descrições livres para intenções sonoras PT e EN."""
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess
import tempfile
import sys
import shutil

from rank_sfx import rank, _intent, _words, _SUBJECTS


# Duas formulações independentes por língua. Os embeddings representam intenções,
# não o áudio. A seleção final continua verificando metadados e análise acústica.
ANCHORS = {
    "mouse click": [["selecionar uma opção do menu", "apertar o botão de enviar"],
                    ["select an option from a menu", "press the send button"]],
    "keyboard typing": [["alguém escrevendo no computador", "alguém escrevendo um comando no terminal"],
                        ["someone entering text on a computer", "a developer entering a command in the terminal"]],
    "notification": [["o pedido foi concluído com sucesso", "avise que a operação deu certo"],
                     ["the order is complete", "let the user know the operation succeeded"]],
    "whoosh": [["algo cruza a tela velozmente", "uma janela desliza de um lado para o outro"],
               ["something flies across the screen at speed", "a window slides from left to right"]],
    "impact": [["um objeto grande cai no chão", "a marca chega com força no final"],
               ["a big object lands on the ground", "the logo lands with a heavy punch"]],
    "riser": [["a expectativa aumenta até a revelação", "criar suspense antes do grande anúncio"],
              ["build suspense before the announcement", "suspense building up to a reveal"]],
    "paper flip": [["alguém folheando uma revista", "passando para a próxima página do livro"],
                   ["someone leafing through a magazine", "turning to the next page in a book"]],
    "shutter": [["alguém tirando uma foto", "registrar uma imagem na câmera"],
                ["taking a picture", "capturing a photograph on camera"]],
    "applause": [["o público celebra o fim da apresentação", "a plateia aplaude o palestrante"],
                 ["the audience celebrates the end of the performance", "people clap for the speaker"]],
    "steps": [["uma pessoa caminhando pelo corredor", "alguém se aproxima a pé"],
              ["someone walking along the corridor", "a person approaches on foot"]],
    "city ambience": [["movimento nas ruas de uma metrópole", "trânsito e pessoas na calçada"],
                      ["traffic on a busy street", "pedestrians and cars downtown"]],
    "glitch": [["o sinal da imagem está falhando", "interrupção na transmissão de vídeo"],
               ["the video signal is breaking up", "corrupted pixels on a malfunctioning display"]],
}


@lru_cache(maxsize=128)
def _infer(query):
    if sys.platform != "darwin" or not shutil.which("swift"):
        return None
    try:
        command = [shutil.which("swift"), "-module-cache-path",
                   str(Path(tempfile.gettempdir()) / "sound-design-NL2"),
                   str(Path(__file__).with_suffix(".swift"))]
        result = subprocess.run(command, input=json.dumps(dict(query=query, anchors=ANCHORS)),
                                capture_output=True, text=True, timeout=65, check=True)
        scores = json.loads(result.stdout)
        pairs = sorted(((v,k) for k,v in scores.items() if k in ANCHORS), reverse=True)
        if len(pairs) > 1:
            return pairs[0][1], pairs[0][0], pairs[0][0] - pairs[1][0]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def semantic_rank(rows, query, limit=5, exclude=(), recent=(), prefer=(), max_duration=None):
    """Busca direta para entidades claras. Infere uma ação só com margem suficiente."""
    intent = _intent(query)
    if intent is None or limit <= 0:
        return []
    want, ban, _ = intent
    argv = dict(limit=limit, exclude=exclude, recent=recent, prefer=prefer, max_duration=max_duration)
    direct = rank(rows, query, **argv)
    explicit = _SUBJECTS | {"click", "transition", "texture", "switch", "air", "foley"}
    if want & explicit or len(_words(query)) < 3 or len(query) > 350:
        return direct
    phrase = re.split(r"\b(?:sem|evitar|nao|não|without|avoid|not|excluding)\b", query.casefold())[0]
    if len(_words(phrase)) < 3:
        return direct
    hit = _infer(phrase)
    if not hit or hit[1] < .53 or (hit[2] < .065 and hit[1] < .975):
        return direct
    label, cosine, margin = hit
    # Sentenças curtas em português podem ter cosseno alto mesmo sem relação.
    # Exija pelo menos uma pista de conteúdo além da proximidade vetorial.
    context = {w for group in ANCHORS[label] for s in group for w in _words(s) if len(w) >= 4}
    context -= {"alguem", "someone", "something", "person", "pessoa", "algo", "para", "antes",
                "grande", "from", "with", "into", "down", "esta", "outro", "the", "lado"}
    if not set(_words(phrase)) & context:
        return direct
    if ban & set(label.split()):
        return direct
    selected = rank(rows, f"{label}, {query}", **argv)
    for r in selected:
        r["reasons"].append(f"Intenção via NLEmbedding: {label} (cosseno {cosine:.2f}, margem {margin:.2f})")
    return selected

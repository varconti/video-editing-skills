#!/usr/bin/env python3
"""Compare posições de um mesmo detalhe já projetado na tela, em pixels."""
import argparse
import json
import math
from pathlib import Path


def measure(samples, cut=None):
    if not isinstance(samples, list) or len(samples) < 2:
        raise ValueError("Informe no mínimo dois quadros.")
    points = {}
    for row in samples:
        if (not isinstance(row, list) or len(row) != 3 or type(row[0]) is not int
                or not all(type(x) in (int, float) and math.isfinite(x) for x in row[1:])):
            raise ValueError("Use uma lista de [quadro inteiro, x, y] em pixels finitos.")
        n, x, y = row
        if points and n != next(reversed(points)) + 1:
            raise ValueError("Forneça quadros consecutivos em ordem, sem duplicatas.")
        points[n] = (x, y)
    if cut is not None and not all(i in points for i in range(cut-2, cut+2)):
        raise ValueError("Para o corte N são necessários os quadros de N−2 a N+1.")
    out = []
    previous = None
    for n in list(points)[1:]:
        a, b = points[n-1], points[n]
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = math.hypot(dx, dy)
        if not math.isfinite(length):
            raise ValueError("Deslocamento fora da faixa numérica.")
        angle = None
        if length and previous is not None:
            ux, uy = previous
            angle = math.degrees(math.atan2(abs(ux*dy-uy*dx), ux*dx+uy*dy))
        previous = (dx/length, dy/length) if length else None
        out.append(dict(quadro=n, dx=dx, dy=dy, px_por_quadro=length, mudanca_graus=angle))
    data = {"passos": out}
    if cut is not None:
        data["emenda"] = {label: out[k-samples[0][0]-1]["px_por_quadro"]
                          for label, k in zip(("antes","corte","depois"), (cut-1,cut,cut+1))}
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("arquivo", type=Path, help="JSON com [[quadro, x, y], ...] em coordenadas de tela")
    ap.add_argument("--corte", type=int, help="Primeiro quadro do plano de chegada")
    args = ap.parse_args()
    try:
        values = json.loads(args.arquivo.read_text(encoding="utf-8"))
        print(json.dumps(measure(values, args.corte), ensure_ascii=False, allow_nan=False, indent=2))
    except (ValueError, OSError, OverflowError) as e:
        ap.error(str(e))


if __name__ == "__main__":
    main()

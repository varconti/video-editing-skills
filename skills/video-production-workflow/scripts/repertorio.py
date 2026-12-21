#!/usr/bin/env python3
"""Busca local por problema de cena, técnica ou autor. Não altera projetos."""
import argparse
import json
from pathlib import Path
import re
import unicodedata


def norm(value):
    text = unicodedata.normalize("NFD", value.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


def score(item, tokens):
    labels = [norm(item["id"]), norm(item["autor"]), norm(item["titulo"])] + [norm(s) for s in item["tags"]]
    label_words = " ".join(labels).split()
    symptom = norm(item["quando"]).split()
    words = norm(" ".join(item[k] for k in ("teste", "observado", "limite"))).split()
    total = 0
    for token in tokens:
        if token in label_words:
            total += 12
        elif token in symptom:
            total += 6
        elif token in words:
            total += 2
        elif len(token) >= 4 and any(w.startswith(token) for w in label_words + symptom + words):
            total += 1
        else:
            return 0
    return total + (30 if tokens and " ".join(tokens) in labels else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("busca", nargs="*", help="Ex. mosaico, velocidade, roteiro")
    ap.add_argument("--arquivo", type=Path, help="Catálogo JSON local alternativo")
    ap.add_argument("--autor", default="")
    ap.add_argument("--estilos",action="store_true",help="Somente direções visuais do catálogo de estilos")
    ap.add_argument("--linguagem",default="",help="Filtrar estilos pela linguagem do filme, como SaaS Demo")
    ap.add_argument("--id", help="Uma ficha pelo identificador exato")
    ap.add_argument("--limite", type=int, default=None, help="Máximo de fichas, por padrão 3 em buscas")
    ap.add_argument("--lista", action="store_true", help="Mostrar apenas índice curto")
    ap.add_argument("--json", action="store_true", help="Saída estruturada")
    args = ap.parse_args()
    if args.limite is not None and args.limite < 1:
        ap.error("Use --limite maior que zero.")
    source = args.arquivo or Path(__file__).resolve().parents[1] / "references" / "repertorio.json"
    try:
        rows = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("O catálogo deve conter uma lista de fichas.")
        for row in rows:
            if (not isinstance(row, dict) or
                    not all(isinstance(row.get(k), str) and row[k].strip() for k in ("id", "titulo"))):
                raise ValueError("Cada ficha deve informar id e titulo em texto.")
            for key in ("autor", "quando", "teste", "observado", "limite", "base", "url"):
                if not isinstance(row.setdefault(key, ""), str):
                    raise ValueError(f"Use texto para {key}.")
            if "estilo" in row and not isinstance(row["estilo"], dict):
                raise ValueError("estilo deve ser um objeto.")
            for values in (row.setdefault("tags", []), row.get("estilo", {}).setdefault("bases", [])):
                if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                    raise ValueError("Use listas de texto para tags e estilo.bases.")
    except (OSError, ValueError) as err:
        ap.error(f"Confira o catálogo ou use --arquivo. {err}")
    terms = norm(" ".join(args.busca)).split()
    ranked = []
    for row in rows:
        if (args.estilos or args.linguagem) and "estilo" not in row:
            continue
        if args.linguagem and norm(args.linguagem) not in [norm(b) for b in row["estilo"]["bases"]]:
            continue
        if args.id and row["id"] != args.id:
            continue
        if norm(args.autor) not in norm(row["autor"]):
            continue
        weight = score(row, terms)
        if weight:
            ranked.append((weight, row))
    brief = args.lista or not (terms or args.id or args.autor or args.json or args.linguagem)
    limit = args.limite if args.limite is not None else 3 if terms and not brief else len(ranked)
    found = [r for _, r in sorted(ranked, key=lambda t: -t[0])[:limit]]
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    elif not found:
        print("Nenhuma ficha. Tente menos palavras ou consulte --lista.")
    else:
        for r in found:
            label = "  /  ".join(filter(None, (r["autor"], r["titulo"])))
            print(f"{r['id']}  ·  {label}")
            if not brief:
                for key in ("quando", "teste", "limite", "observado", "base", "url"):
                    if r[key]:
                        print("  " + key.upper() + "  " + r[key])
                print()
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())

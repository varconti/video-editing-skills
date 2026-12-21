#!/usr/bin/env python3
"""Selecione referências públicas por autor, duração e assunto. Nenhuma mídia é baixada."""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

CATEGORIES = "all ai developer-tools design motion productivity consumer hardware other".split()
ENDPOINT = "https://whatships.com/mcp/"


def lookup(query, category):
    if (not re.fullmatch(r"[\w @.+#-]{1,64}", query) or ".." in query
            or "@" in query[1:] or len(query.split()) > 6 or not query.strip()):
        raise ValueError("Use apenas um termo público curto. Não envie links, e-mails ou briefings.")
    args = {"query": query, "category": category, "limit": 50}
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "search_videos", "arguments": args}}
    response = subprocess.run(
        ["curl", "--disable", "--silent", "--show-error", "--fail", "--max-time", "18",
         "--max-filesize", "2000000", "--header", "Content-Type: application/json",
         "--header", "Accept: application/json, text/event-stream", "--data-binary", "@-", ENDPOINT],
        input=json.dumps(request).encode(), stdout=subprocess.PIPE, timeout=22, check=True)
    return json.loads(response.stdout)


def clean(value, size=160):
    return " ".join("".join(c if c.isprintable() else " " for c in str(value)).split())[:size]


def words(value):
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return set(re.findall(r"[a-z0-9]+", text.casefold()))


def unpack(raw):
    if not isinstance(raw, dict) or "error" in raw:
        raise ValueError("Resposta MCP inválida.")
    data = raw.get("result", raw)
    if not isinstance(data, dict) or data.get("isError"):
        raise ValueError("A busca falhou. Confira o servidor.")
    data = data.get("structuredContent", data)
    if not isinstance(data, dict) or not isinstance(data.get("videos"), list):
        raise ValueError("Esperava structuredContent com videos. Metadados ausentes.")
    return data


def select(data, opts):
    source = data["videos"]
    total = data.get("totalMatched")
    if type(total) is not int or total < len(source):
        total = None
    wanted = words(opts.prefer)
    author = opts.author.lstrip("@").casefold()
    ranked, seen, invalid = [], set(), 0
    for row in source:
        if not isinstance(row, dict):
            invalid += 1
            continue
        url, tweet = str(row.get("url", "")), str(row.get("tweetUrl", ""))
        page = re.fullmatch(r"https://whatships\.com/videos/([a-zA-Z0-9_-]+)/?", url)
        post = re.fullmatch(r"https://(?:www\.)?(?:x|twitter)\.com/(\w+)/status/([0-9]+)/?", tweet, re.ASCII)
        handle = str(row.get("authorHandle", "")).lstrip("@").casefold()
        seconds = row.get("durationSeconds")
        if (not page or not post or type(seconds) not in (float, int)
                or not 0 < seconds < 86400 or not re.fullmatch("[a-z0-9_]+", handle)
                or not row.get("title")):
            invalid += 1
            continue
        if author and (handle != author or post[1].casefold() != author):
            continue
        if opts.category != "all" and row.get("category") != opts.category:
            continue
        if seconds < opts.min_seconds or seconds > opts.max_seconds or post[2] in seen:
            continue
        seen.add(post[2])
        tokens = words(" ".join(str(row.get(k, "")) for k in ("title", "product", "tags", "description")))
        matches = sorted(wanted & tokens)
        item = dict(slug=page[1], title=clean(row["title"]), author="@"+handle, seconds=seconds,
                    date=clean(row.get("publishedAt", ""), 10), matches=matches, url=url, tweetUrl=tweet)
        distance = abs(seconds-opts.target) if opts.target else 0
        ranked.append(((-len(matches), distance), item))
    ranked.sort(key=lambda pair: pair[0])
    return dict(totalMatched=total, received=len(source), skippedInvalid=invalid,
                truncated=(total > len(source) if total is not None else None),
                eligible=len(ranked), evidence="catalog_metadata_only",
                selected=[x[1] for x in ranked[:opts.limit]])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path, help="JSON local da busca MCP, sem acesso à rede")
    mode.add_argument("--public-query", help="Único texto enviado ao What Ships, junto da categoria pública")
    p.add_argument("--category", choices=CATEGORIES, default="all")
    p.add_argument("--author", default="", help="Conta exata no X")
    p.add_argument("--min-seconds", type=int, default=0)
    p.add_argument("--max-seconds", type=int, default=86400)
    p.add_argument("--target", type=int, help="Duração ideal em segundos, usada para desempate")
    p.add_argument("--prefer", default="", help="Palavras locais em inglês para ordenar as referências")
    p.add_argument("--limit", type=int, default=3)
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    if not (0 <= args.min_seconds <= args.max_seconds and 1 <= args.limit <= 50
            and (args.target is None or args.target > 0)):
        p.error("Use durações válidas e limite entre 1 e 50.")
    try:
        raw = json.loads(args.input.read_text(encoding="utf-8")) if args.input else lookup(args.public_query, args.category)
        report = select(unpack(raw), args)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("Consulta indisponível.", str(error)[:180], file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"Catálogo · {report['received']} recebidos · {report['eligible']} elegíveis · "
          f"{report['skippedInvalid']} inválidos · somente metadados")
    if report["truncated"]:
        print(f"Busca parcial de {report['totalMatched']} resultados. Refine a consulta pública.")
    if not report["selected"]:
        print("Nenhuma referência compatível na amostra. Confira os filtros.")
    for v in report["selected"]:
        print(f"{v['title']} · {v['seconds']} s · {v['author']} · {v['date']}")
        print(v["url"], v["tweetUrl"], sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

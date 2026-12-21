#!/usr/bin/env python3
"""Histórico local de motion de um único cliente. Só add grava."""
import argparse
from datetime import date
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata


CATALOG = ".client-motion.json"
KINDS = ("ui", "gesto", "camera", "som", "transicao", "tipografia", "textura", "outro")
FIELDS = ("id", "version", "kind", "source", "part", "use", "limits", "approved_on", "evidence")
NOTICE = "Histórico apenas. Verifique o contexto, os direitos e o feedback atual antes de qualquer novo uso."


def clean(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 350
            or not value.isprintable() or value.strip() != value
            or re.search(r"://|[?&=]|(?:password|token|api[_-]?key|senha)\s*:", value, re.I)):
        raise ValueError("Use apenas metadados curtos, sem URLs, credenciais ou conteúdo privado.")
    return value


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}", clean(value)):
        raise ValueError("Use identificadores simples, sem espaços.")
    return value


def validate(row, *, new=False):
    fields = set(FIELDS) if new else set(FIELDS) | {"sha256"}
    if not isinstance(row, dict) or set(row) != fields:
        raise ValueError("Registro incompatível.")
    for value in row.values():
        clean(value)
    identifier(row["id"])
    identifier(row["version"])
    if row["kind"] not in KINDS or (not new and not re.fullmatch("[0-9a-f]{64}", row["sha256"])):
        raise ValueError("Categoria ou assinatura inválida.")
    if (not re.fullmatch(r"[a-z][a-z0-9_-]{0,23}:[A-Za-z0-9][A-Za-z0-9._:-]{1,119}", row["evidence"])
            or row["evidence"].split(":")[-1].casefold() in {"pending", "pendente", "tbd", "todo", "unknown", "?"}
            or not re.fullmatch(r"\d{4}-\d\d-\d\d", row["approved_on"])
            or date.fromisoformat(row["approved_on"]) > date.today()):
        raise ValueError("Indique a decisão conferida como sistema:id e a data real AAAA-MM-DD.")
    path = Path(row["source"])
    if (path.is_absolute() or ".." in path.parts or "\\" in row["source"]
            or ":" in row["source"] or path.name == CATALOG
            or path.suffix.lower() in {"", ".mp4", ".mov", ".webm", ".mxf", ".gif", ".mp3", ".wav", ".png", ".jpg"}):
        raise ValueError("Indique arquivo editável relativo à raiz, sem render ou travessia de pastas.")
    return row["id"].casefold(), row["version"].casefold()


def digest(root, source):
    path = (root / source).resolve(strict=True)
    if root not in path.parents or not path.is_file() or path.name == CATALOG:
        raise ValueError("Fonte externa ou inválida.")
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def read(catalog, client):
    if catalog.is_symlink():
        raise ValueError("O catálogo não pode ser um link.")
    if not catalog.exists():
        return None
    if not catalog.is_file():
        raise ValueError("Catálogo inválido.")
    data = json.loads(catalog.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != 1
            or data.get("client") != client or not isinstance(data.get("items"), list)):
        raise ValueError("Confira o cliente e o formato do catálogo.")
    if len({validate(row) for row in data["items"]}) != len(data["items"]):
        raise ValueError("Há versões duplicadas no catálogo.")
    return data


@contextmanager
def exclusive_catalog(root):
    """Lock edits on Unix and Windows, keeping atomic replacement of the catalog."""
    if os.name == "nt":
        # A temporary lock is created exclusively and removed automatically on close.
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_TEMPORARY
        handle = os.open(root / (CATALOG + ".lock"), flags, 0o600)
        try:
            yield
        finally:
            os.close(handle)
    else:
        import fcntl
        handle = os.open(root, os.O_RDONLY)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield
        finally:
            os.close(handle)


def add(args, root, catalog):
    with exclusive_catalog(root):
        return append_record(args, root, catalog)


def append_record(args, root, catalog):
    row = {field: getattr(args, field) for field in FIELDS}
    key = validate(row, new=True)
    temp = None
    try:
        data = read(catalog, args.client)
        if data is None:
            if not args.init:
                raise ValueError("Confira se já há biblioteca equivalente antes de usar --init.")
            data = {"schema": 1, "client": args.client, "items": []}
        if any((old["id"].casefold(), old["version"].casefold()) == key for old in data["items"]):
            raise ValueError("ID e versão já registrados. Preserve o histórico.")
        row["sha256"] = digest(root, row["source"])
        data["items"].append(row)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=root, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, catalog)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return [row]


def words(value):
    text = unicodedata.normalize("NFD", value.casefold())
    return set(re.findall("[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


def find(args, root, catalog):
    data = read(catalog, args.client)
    if data is None:
        return []
    matches, hashes = [], {}
    for row in data["items"]:
        if any(getattr(args, k) and getattr(args, k) != row[k] for k in ("id", "kind", "version")):
            continue
        if not words(args.query) <= words(" ".join(row[k] for k in ("id", "kind", "part", "use", "limits"))):
            continue
        source = row["source"]
        if source not in hashes:
            try:
                hashes[source] = digest(root, source)
            except FileNotFoundError:
                hashes[source] = "missing"
            except (ValueError, OSError, RuntimeError):
                hashes[source] = "blocked"
        current = hashes[source]
        state = current if current in ("missing", "blocked") else "match" if current == row["sha256"] else "changed"
        matches.append(dict(row, source_state=state))
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("find", "add"):
        command = sub.add_parser(action, allow_abbrev=False)
        command.add_argument("--root", required=True, type=Path)
        command.add_argument("--client", required=True)
        for field in FIELDS if action == "add" else ("id", "kind", "version"):
            command.add_argument("--" + field.replace("_", "-"), required=action == "add",
                                 choices=KINDS if field == "kind" else None)
        if action == "add":
            command.add_argument("--confirmed", action="store_true", required=True,
                                 help="Conferi a aprovação explícita desta versão e a fonte editável.")
            command.add_argument("--init", action="store_true", help="Verifiquei que não há catálogo equivalente.")
        else:
            command.add_argument("--query", default="")
    args = parser.parse_args()
    try:
        identifier(args.client)
        root = args.root.resolve(strict=True)
        if not root.is_dir() or root == root.parent:
            raise ValueError("Informe a pasta de produção de um único cliente.")
        items = (add if args.action == "add" else find)(args, root, root / CATALOG)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps({"client": args.client, "notice": NOTICE, "items": items}, ensure_ascii=False, indent=2))
    return 0 if items and all(i.get("source_state", "match") == "match" for i in items) else 1


if __name__ == "__main__":
    raise SystemExit(main())

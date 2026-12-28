"""Read table definitions and table use from SQL files and from SQL inside strings."""

import re

NAME = r"[`\"\[]?([\w$]+)[`\"\]]?"
QUALIFIED = rf"(?:[`\"\[]?[\w$]+[`\"\]]?\s*\.\s*)?{NAME}"
CREATE = re.compile(rf"\bCREATE\s+(?:TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{QUALIFIED}\s*\(", re.I)
ALTER = re.compile(rf"\bALTER\s+TABLE\s+(?:ONLY\s+)?{QUALIFIED}\s+ADD\s+([^;]+)", re.I)
REFERENCES = re.compile(rf"\bREFERENCES\s+{QUALIFIED}\s*(?:\(([^)]*)\))?", re.I)
USES = [("out", rf"\bINSERT\s+(?:OR\s+\w+\s+|IGNORE\s+)?INTO\s+{QUALIFIED}"), ("out", rf"\bUPDATE\s+{QUALIFIED}\s+(?:\w+\s+)?SET\b"),
        ("out", rf"\bDELETE\s+FROM\s+{QUALIFIED}"), ("in", rf"(?<!DELETE)\s\bFROM\s+{QUALIFIED}"), ("in", rf"\bJOIN\s+{QUALIFIED}")]
USES = [(way, re.compile(p, re.I)) for way, p in USES]
GENERIC = {"id", "name", "created_at", "updated_at", "deleted_at", "created", "updated", "status", "description", "type"}


def _split(text):
    parts, depth, part = [], 0, ""
    for c in text:
        depth += (c == "(") - (c == ")")
        if c == "," and not depth:
            parts.append(part)
            part = ""
        else:
            part += c
    return [p.strip() for p in [*parts, part] if p.strip()]


def _names(text):
    return [re.sub(r"[`\"\[\]\s]", "", n) for n in text.split(",")]


def _constraint(table, text, column=None):
    """Read PRIMARY KEY, UNIQUE and FOREIGN KEY from a column or a table constraint."""
    listed = re.search(r"\bPRIMARY\s+KEY\s*(?:CLUSTERED\s*)?\(([^)]*)\)", text, re.I)
    if listed:
        table["primary"] = _names(listed[1])
    elif column and re.search(r"\bPRIMARY\s+KEY\b", text, re.I):
        table["primary"] = [column]
    listed = re.search(r"\bUNIQUE\s*(?:KEY|INDEX)?\s*[`\"\w]*\s*\(([^)]*)\)", text, re.I)
    if listed:
        table["unique"].append(_names(listed[1]))
    elif column and re.search(r"\bUNIQUE\b", text, re.I):
        table["unique"].append([column])
    ref = REFERENCES.search(text)
    if ref:
        own = re.search(r"\bFOREIGN\s+KEY\s*[`\"\w]*\s*\(([^)]*)\)", text, re.I)
        cols = _names(own[1]) if own else [column] if column else []
        table["links"].append({"columns": cols, "to": ref[1], "target": _names(ref[2]) if ref[2] else [], "declared": True})


def schema(chunks):
    """chunks: (file, first line, text, is a SQL file). Returns (tables, table uses in code)."""
    tables, uses, alters = {}, [], []
    for path, first, text, _ in chunks:
        text = re.sub(r"--[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
        for m in CREATE.finditer(text):
            depth, i = 1, m.end()
            while i < len(text) and depth:
                depth += (text[i] == "(") - (text[i] == ")")
                i += 1
            t = {"name": m[1], "file": path, "line": first + text.count("\n", 0, m.start()), "columns": [],
                 "primary": [], "unique": [], "links": []}
            for item in _split(text[m.end():i - 1]):
                if re.match(r"(CONSTRAINT|PRIMARY|UNIQUE|FOREIGN|CHECK|KEY|INDEX|EXCLUDE|FULLTEXT)\b", item, re.I):
                    _constraint(t, item)
                    continue
                c = re.match(rf"{NAME}\s*(\w+(?:\s*\([^)]*\))?)?(.*)", item, re.S)
                if c and not c[1].isdigit():  # a stray number is a typo, not a column
                    t["columns"].append({"name": c[1], "type": c[2] or "", "required": bool(re.search(r"\bNOT\s+NULL\b", item, re.I))})
                    _constraint(t, item, c[1])
            tables.setdefault(t["name"].lower(), t)
        alters += [(m[1].lower(), m[2]) for m in ALTER.finditer(text)]
        for way, p in USES:
            uses += [(path, first + text.count("\n", 0, m.start(1)), m[1], way) for m in p.finditer(text)]
    for name, text in alters:
        if name in tables:
            _constraint(tables[name], text)
    _infer(tables)
    return sorted(tables.values(), key=lambda t: t["name"]), uses


def _infer(tables):
    for t in tables.values():
        linked = {c.lower() for link in t["links"] for c in link["columns"]}
        for c in t["columns"]:  # customer_id with no constraint still points at customers
            m = re.match(r"(\w+?)_?id$", c["name"], re.I)
            if not m or c["name"].lower() in linked:
                continue
            stem = m[1].lower()
            for guess in (stem, stem + "s", stem + "es", re.sub("y$", "ies", stem), "tbl_" + stem):
                if guess in tables and tables[guess] is not t:
                    t["links"].append({"columns": [c["name"]], "to": tables[guess]["name"], "target": [], "declared": False})
                    break
    for t in tables.values():
        t["general"] = []
        own = {c["name"].lower() for c in t["columns"]} - GENERIC
        for link in t["links"]:
            if t["primary"] and [c.lower() for c in link["columns"]] == [c.lower() for c in t["primary"]]:
                t["general"].append(f"its key is also a link to {link['to']}, so it may be a kind of {link['to']}")
        for u in tables.values():
            shared = sorted(own & ({c["name"].lower() for c in u["columns"]} - GENERIC))
            if u["name"] > t["name"] and len(shared) >= 3:
                t["general"].append(f"shares {', '.join(shared)} with {u['name']}, so both may be kinds of one thing")

"""Check the written documents against the program database.

This catches missing parts and broken or outdated evidence. It cannot tell whether a sentence is true.
"""

import os
import re

from facts import digest, walk
from render import is_test

CITE = re.compile(r"`([^`\n]+?\.\w+):(\d+)(?:-(\d+))?`")
NEEDED = ("overview.md", "requirements.md", "design.md", "history.md")


def review(db, root, output):
    """Return (problems, notes)."""
    problems, notes, texts = [], [], {}
    for name in NEEDED:
        path = os.path.join(output, name)
        if not os.path.isfile(path):
            problems.append(f"{name}: missing")
            continue
        with open(path, encoding="utf-8-sig") as f:
            texts[name] = f.read()

    known = {f["path"]: f for f in db["files"]}
    now, lines = {}, {}
    for path, full in walk(root, output):
        with open(full, "rb") as f:
            data = f.read()
        now[path], lines[path] = digest(data), len(data.splitlines())
    stale = sorted(p for p, f in known.items() if now.get(p) != f["sha"])
    if stale:
        problems.append(f"the code changed since the last scan ({', '.join(stale[:5])}{' …' if len(stale) > 5 else ''}): "
                        "scan again, then recheck what cites it")

    cited = set()
    for name, text in texts.items():
        for n, line in enumerate(text.splitlines(), 1):
            if re.search(r"\bTODO\b", line):
                problems.append(f"{name}:{n}: TODO left")
            for m in CITE.finditer(line):
                path, a, b = m[1], int(m[2]), int(m[3] or m[2])
                if path not in lines:
                    problems.append(f"{name}:{n}: cites {path}, which is not in the project")
                elif not 1 <= a <= b <= lines[path]:
                    problems.append(f"{name}:{n}: cites {m[0]}, but the file has {lines[path]} lines")
                else:
                    cited.add(path)
            row = re.match(r"\|\s*((?:FR|DR|QR)-\d+)\s*\|", line)
            if row and "TODO" not in line:
                if not CITE.search(line):
                    problems.append(f"{name}:{n}: {row[1]} has no `file:line` evidence")
                if not re.search(r"\|\s*\**(high|medium|low)\**\s*\|\s*$", line, re.I):
                    problems.append(f"{name}:{n}: {row[1]} needs a confidence of high, medium or low")

    ids = re.findall(r"^\|\s*((?:FR|DR|QR)-\d+)\s*\|", texts.get("requirements.md", ""), re.M)
    problems += [f"requirements.md: {i} is used twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    if "design.md" in texts:
        for path in known:
            if is_test(path):
                continue
            part = re.search(rf"^##+ `{re.escape(path)}`[ \t]*$(.*?)(?=^##? |\Z)", texts["design.md"], re.M | re.S)
            if not part:
                problems.append(f"design.md: no section for {path}")
            elif len(part[1].split()) < 5:
                problems.append(f"design.md: the section for {path} is empty")
    uncited = [p for p in known if not is_test(p) and p not in cited]
    if uncited:
        notes.append(f"{len(uncited)} source file(s) are never cited as evidence: {', '.join(uncited[:8])}{' …' if len(uncited) > 8 else ''}")
    if db["not_analysed"]:
        notes.append(f"{len(db['not_analysed'])} file(s) were not analysed: see generated/01-information.md")
    return problems, notes

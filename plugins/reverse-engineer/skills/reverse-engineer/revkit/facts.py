"""Build the program database: every fact that can be read from the source without running it.

A routine's `flow` is a list of steps, the same shape in every language:
  ["do", line, text]  ["exit", line, text]  ["break", line]  ["continue", line]
  ["if", line, condition, then, else]       ["loop", line, header, body]
  ["switch", line, subject, [[label, body], ...]]
  ["try", line, body, [[error, handler], ...]]
"""

import hashlib
import json
import os
import posixpath
import re
import subprocess
from collections import Counter, defaultdict

import brace_lang
import python_lang
import sql_lang

LANGS = {".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
         ".ts": "typescript", ".tsx": "typescript", ".java": "java", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp",
         ".cxx": "cpp", ".hpp": "cpp", ".cs": "csharp", ".go": "go", ".php": "php", ".sql": "sql"}
# Recognised and counted, but not analysed. The report says so.
OTHER = {".rb": "ruby", ".rs": "rust", ".kt": "kotlin", ".swift": "swift", ".scala": "scala", ".vb": "visual basic",
         ".cbl": "cobol", ".cob": "cobol", ".pl": "perl", ".r": "r", ".lua": "lua", ".m": "objective-c", ".pas": "pascal",
         ".sh": "shell", ".ps1": "powershell", ".html": "html", ".css": "css", ".vue": "vue", ".ipynb": "notebook",
         ".f90": "fortran", ".asm": "assembly", ".s": "assembly"}
SKIP_DIRS = {"node_modules", "bower_components", "vendor", "dist", "build", "out", "target", "venv", "env", "bin", "obj",
             "__pycache__", "site-packages", "coverage"}
MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt", "setup.py", "pom.xml", "build.gradle", "go.mod",
             "composer.json", "Makefile", "CMakeLists.txt", "Dockerfile", "docker-compose.yml"}
MAX_BYTES = 1_000_000

# (where the data lives, direction, pattern). Matched against code with strings and comments blanked out.
IO = [(kind, way, re.compile(p)) for kind, way, p in [
    ("files", "in", r"\.read_(?:text|bytes)\(|\bjson\.load\(|\bcsv\.(?:Dict)?[rR]eader\(|\bFile(?:Reader|InputStream)\b|\bFiles\.(?:read|lines|newBufferedReader)"
                    r"|\breadFile(?:Sync)?\(|\bcreateReadStream\(|\bFile\.(?:ReadAll|OpenRead)|\bStreamReader\b|\bos\.(?:ReadFile|Open)\(|\bfile_get_contents\(|\bifstream\b"),
    ("files", "out", r"\.write_(?:text|bytes)\(|\bjson\.dump\(|\bcsv\.(?:Dict)?[wW]riter\(|\bFile(?:Writer|OutputStream)\b|\bFiles\.write|\bwriteFile(?:Sync)?\("
                     r"|\bappendFile(?:Sync)?\(|\bcreateWriteStream\(|\bFile\.(?:WriteAll|AppendAll|Create)|\bStreamWriter\b|\bos\.(?:WriteFile|Create)\(|\bfile_put_contents\(|\bofstream\b"),
    ("console", "in", r"(?<![\w.])input\(|\bsys\.(?:stdin|argv)\b|\bparse_args\(|\bSystem\.in\b|\breadline\b|\bscanf\(|\bConsole\.Read|\bfmt\.Scan|\bcin\s*>>|\bprocess\.(?:stdin|argv)\b|\bprompt\("),
    ("console", "out", r"(?<![\w.])print\(|\bsys\.(?:stdout|stderr)\b|\bSystem\.(?:out|err)\b|\bprintf\(|\bputs\(|\bconsole\.(?:log|error|warn|info)\(|\bConsole\.Write|\bfmt\.Print|\bcout\s*<<|\becho\b"),
    ("network", "both", r"\brequests\.(?:get|post|put|patch|delete|request|Session)\(|\burlopen\(|\bhttpx\.|\baiohttp\.|\bsocket\.socket\(|(?<![\w.])fetch\(|\baxios\b|\bXMLHttpRequest\b|\bHttpClient\b"
                        r"|\bhttp\.(?:Get|Post|NewRequest|ListenAndServe)\b|\bcurl_exec\(|\bHttpURLConnection\b|\bServerSocket\b"),
    ("database", "both", r"\.execute(?:many|script)?\(|\bsqlite3\.connect\(|\bexecute(?:Query|Update)\(|\bprepareStatement\(|\bdb\.(?:Query|Exec|query)\w*\(|\bmysqli_query\(|\bnew PDO\b|\bSqlCommand\b"),
    ("environment", "in", r"\bos\.(?:environ|getenv|Getenv)\b|\bprocess\.env\b|\bSystem\.getenv\(|\bGetEnvironmentVariable\(|(?<![\w.])getenv\(|\$_ENV\b"),
    ("web request", "in", r"\$_(?:GET|POST|REQUEST|COOKIE|FILES)\b|\breq\.(?:body|params|query)\b|\brequest\.(?:form|args|json|getParameter)\b"),
    ("web response", "out", r"\bres\.(?:send|json|render|status)\(|\brender_template\(|\bjsonify\("),
    ("other programs", "out", r"\bsubprocess\.|\bos\.(?:system|popen)\(|\bchild_process\b|\bRuntime\.getRuntime\(|\bProcessBuilder\b|\bProcess\.Start\(|\bexec\.Command\(|(?<![\w.])(?:system|popen|shell_exec)\("),
    ("browser storage", "in", r"\b(?:local|session)Storage\.getItem\("),
    ("browser storage", "out", r"\b(?:local|session)Storage\.(?:setItem|removeItem|clear)\("),
    ("screen", "in", r"\baddEventListener\(|\bkeyPressed\b|\bactionPerformed\b|\bmouse(?:Pressed|Clicked|Moved)\b"),
    ("screen", "out", r"\bdocument\.\w+|\.innerHTML\b|\.textContent\b|\brepaint\(|\bpaint(?:Component)?\(|\.(?:draw|fill)(?:Rect|Oval|String|Image|Text|Arc)\("),
]]
OPEN = re.compile(r"(?<![\w.])(?:open|fopen)\(")

LEADS = [(why, re.compile(p)) for why, p in [
    ("runs text as code", r"(?<![\w.])(?:eval|exec)\(|\bnew Function\("),
    ("runs a shell command", r"\bshell\s*=\s*True|\bos\.(?:system|popen)\(|\bchild_process\.exec\(|\bRuntime\.getRuntime\(|(?<![\w.])(?:system|popen|shell_exec|passthru)\("),
    ("loads objects that can carry code", r"\bpickle\.loads?\(|\byaml\.load\(|\bmarshal\.loads?\(|\breadObject\(|\bunserialize\(|\bBinaryFormatter\b"),
    ("copies memory without a length check", r"(?<![\w.])(?:strcpy|strcat|sprintf|gets)\("),
    ("uses a weak hash", r"\b(?:md5|sha1|MD5|SHA1)\s*\(|\bMD5\.Create\("),
    ("turns off certificate checks", r"\bverify\s*=\s*False|\bInsecureSkipVerify\s*:\s*true|\brejectUnauthorized\s*:\s*false"),
    ("writes raw HTML", r"\.innerHTML\s*\+?=|\bdangerouslySetInnerHTML\b|\bdocument\.write\("),
]]
SECRET_NAME = r"(?:pass(?:word|wd|phrase)?|secret|token|api_?key|private_?key|credential)s?"
HARDCODED = re.compile(rf"(?i)\b\w*{SECRET_NAME}[\"']?\s*(?::\s*\w+\s*)?[:=]\s*([\"'])(?!\1)[^\"'\s]{{6,}}\1")
SECRET_VALUE = re.compile(rf"(?i)(\w*{SECRET_NAME}[\"']?\]?\s*(?:[:=!]+|==)\s*[bfru]{{0,2}})([\"'`]).*?\2")
KEY_SHAPES = re.compile(r"\b(?:sk-[\w-]{16,}|gh[opsu]_\w{20,}|github_pat_\w{20,}|hf_\w{20,}|AKIA[0-9A-Z]{16}|xox[abps]-[\w-]{10,}|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+)")

# Methods of built-in types: a call like x.get() says nothing about which project routine it means.
COMMON = {m for t in (str, bytes, list, dict, set, int, float) for m in dir(t)} | set("""read write close open run start stop
    push map filter forEach reduce slice length size add remove contains toString equals hashCode println print log then
    catch next iterator put set get call apply bind test exec match search send""".split())


def redact(text):
    """Hide values that look like secrets before anything is written to a document."""
    return KEY_SHAPES.sub("[hidden]", SECRET_VALUE.sub(r"\1\2[hidden]\2", text))


def _redact_flow(steps):
    return [[redact(x) if isinstance(x, str) else _redact_flow(x) if isinstance(x, list) else x for x in s] for s in steps]


def walk(root, output):
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")
                         and not os.path.islink(os.path.join(folder, d))
                         and os.path.realpath(os.path.join(folder, d)) != output
                         and not os.path.exists(os.path.join(folder, d, "pyvenv.cfg")))
        for name in sorted(files):
            full = os.path.join(folder, name)
            if not name.startswith(".") and not os.path.islink(full):
                yield os.path.relpath(full, root).replace(os.sep, "/"), full


def digest(data):
    return hashlib.sha256(data).hexdigest()[:16]


def scan(root, output):
    root, output = os.path.realpath(root), os.path.realpath(output)
    db = {"project": os.path.basename(root), "files": [], "routines": [], "types": [], "tables": [], "edges": [],
          "documents": [], "manifests": [], "not_analysed": [], "leads": [], "history": history(root)}
    sources, sql = {}, []
    for path, full in walk(root, output):
        name, ext = posixpath.basename(path), posixpath.splitext(path)[1].lower()
        if name in MANIFESTS:
            db["manifests"].append(path)
        if ext in (".md", ".rst", ".adoc", ".pdf", ".docx") or re.match(r"(readme|changelog|license|history|authors)\b", name, re.I):
            db["documents"].append(path)
        if ext in OTHER:
            db["not_analysed"].append({"path": path, "why": f"{OTHER[ext]} is not supported"})
        if ext not in LANGS:
            continue
        lang = LANGS[ext]
        if os.path.getsize(full) > MAX_BYTES:
            db["not_analysed"].append({"path": path, "why": "larger than 1 MB"})
            continue
        with open(full, "rb") as f:
            data = f.read()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", " ")
        lines = text.count("\n") + 1
        if name.endswith((".min.js", ".bundle.js")) or len(text) / lines > 400:
            db["not_analysed"].append({"path": path, "why": "minified or generated"})
            continue
        entry = {"path": path, "lang": lang, "lines": len(text.splitlines()), "sha": digest(data), "method": "pattern"}
        try:
            if lang == "sql":
                got = {"routines": [], "types": [], "imports": [], "strings": [], "masked": "", "entry": False}
                sql.append((path, 1, text, True))
            elif lang == "python":
                got = python_lang.extract(path, text)
                entry["method"] = "parsed"
            else:
                got = brace_lang.extract(path, text, lang)
        except (SyntaxError, ValueError, RecursionError, IndexError) as e:
            db["not_analysed"].append({"path": path, "why": f"could not be read as {lang}: {type(e).__name__}"})
            continue
        entry["entry"] = got["entry"]
        db["files"].append(entry)
        sources[path] = (text.split("\n"), got["masked"].split("\n"), got)
        for t in got["types"]:
            db["types"].append({**t, "file": path, "method": entry["method"]})
        seen = Counter()
        ids = []
        for r in got["routines"]:
            seen[r["name"]] += 1
            r["name"] += f"@{r['line']}" if seen[r["name"]] > 1 else ""
            r.update(id=f"{path}::{r['name']}", file=path, method=entry["method"], flow=_redact_flow(r["flow"]))
            r["decisions"] = count_decisions(r["flow"])
            ids.append(r)
        for line, s in got["strings"]:
            if re.match(r"\s*(?:SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|WITH|MERGE)\s", s, re.I):
                sql.append((path, line, s, False))
        db["routines"] += ids
        owners = line_owners(ids, entry["lines"])
        find_io(entry, sources[path], owners)
        find_leads(db, path, sources[path])
    imports = link_files(db, sources)
    link_calls(db, sources, imports)
    db["tables"], uses = sql_lang.schema(sql)
    attach_tables(db, uses)
    db["groups"] = parameter_groups(db["routines"])
    db["cycles"] = cycles(db)
    for r in db["routines"]:
        r["calls"] = sorted({c[0] for c in r["calls"]})
    return db


def count_decisions(steps):
    n = 0
    for s in steps:
        if s[0] == "if":
            n += 1 + count_decisions(s[3]) + count_decisions(s[4])
        elif s[0] == "loop":
            n += 1 + count_decisions(s[3])
        elif s[0] == "switch":
            n += len(s[3]) + sum(count_decisions(b) for _, b in s[3])
        elif s[0] == "try":
            n += len(s[3]) + count_decisions(s[2]) + sum(count_decisions(b) for _, b in s[3])
    return n


def line_owners(routines, lines):
    """Which routine each line belongs to: the innermost one."""
    owners = [None] * (lines + 2)
    for r in sorted(routines, key=lambda r: (r["line"], -r["end"], r["name"] != "<module>")):
        for n in range(r["line"], min(r["end"], lines) + 1):
            owners[n] = r
    return owners


def find_io(entry, source, owners):
    raw, masked, _ = source
    for r in {id(o): o for o in owners if o}.values():
        r["io"] = []
    entry["io"] = []
    whole = "\n".join(masked)
    line_of = brace_lang.line_finder(whole)
    hits = {(line_of(m.start()), kind, way) for kind, way, p in IO for m in p.finditer(whole)}
    for m in OPEN.finditer(whole):
        n = line_of(m.start())
        column = m.end() - (whole.rfind("\n", 0, m.start()) + 1)
        mode = re.search(r",\s*(?:mode\s*=\s*)?[\"']([rwaxbt+]+)[\"']", raw[n - 1][column:])
        mode = mode[1] if mode else "r"
        hits.add((n, "files", "both" if "+" in mode else "out" if set(mode) & set("wax") else "in"))
    for n, kind, way in sorted(hits):
        target = owners[n] if n < len(owners) and owners[n] else entry
        target["io"].append([kind, way, n])


def find_leads(db, path, source):
    raw, masked, _ = source
    whole = "\n".join(masked)
    line_of = brace_lang.line_finder(whole)
    found = {(line_of(m.start()), why) for why, p in LEADS for m in p.finditer(whole)}
    for n, line in enumerate(masked, 1):
        if HARDCODED.search(raw[n - 1]) and re.search(SECRET_NAME, line, re.I):
            found.add((n, "may hold a hard-coded secret"))
        if re.search(r"[\"'`]\s*(?:SELECT|INSERT|UPDATE|DELETE)\s", raw[n - 1], re.I) and (
                re.search(r"[\"']\s*(?:\+|%|\.format\()\s*", raw[n - 1]) or re.search(r"\bf[\"'].*\{|`.*\$\{", raw[n - 1])):
            found.add((n, "builds SQL by joining text"))
    db["leads"] += [{"file": path, "line": n, "why": why} for n, why in sorted(found)]


def link_files(db, sources):
    """Resolve imports to project files. Returns {file: {alias: (target file, symbol or None)}}."""
    paths, out = set(sources), {}
    by_module, by_stem = {}, defaultdict(list)
    for p in sorted(paths, key=len, reverse=True):
        stem = posixpath.splitext(p)[0]
        by_stem[posixpath.basename(stem)].append(p)
        if p.endswith(".py"):
            parts = stem.removesuffix("/__init__").split("/")
            for i in range(len(parts)):  # source folders such as src/ are not part of the module name
                by_module[".".join(parts[i:])] = p

    def python(path, module):
        if module.startswith("."):
            level = len(module) - len(module.lstrip("."))
            base = posixpath.dirname(path).split("/") if posixpath.dirname(path) else []
            base = base[:len(base) - (level - 1)]
            stem = "/".join([*base, *filter(None, module.lstrip(".").split("."))])
            return next((c for c in (f"{stem}.py", f"{stem}/__init__.py".lstrip("/")) if c in paths), None)
        beside = posixpath.join(posixpath.dirname(path), module.replace(".", "/") + ".py")
        return beside if beside in paths else by_module.get(module)

    for f in db["files"]:
        path, names, targets, outside = f["path"], {}, set(), set()
        for i in sources[path][2]["imports"]:
            module, hit = i["module"], None
            if f["lang"] == "python":
                if i["name"]:
                    sub = python(path, module + ("" if module.endswith(".") else ".") + i["name"])
                    hit = sub or python(path, module)
                    if hit:
                        names[i["alias"]] = (hit, None if sub else i["name"])
                else:
                    hit = python(path, module)
                    if hit:
                        names[i["alias"]] = (hit, None)
            elif f["lang"] in ("java", "csharp") or "\\" in module:
                hit = next((p for p in by_stem.get(re.split(r"[.\\]", module)[-1], []) if p.endswith(posixpath.splitext(path)[1])), None)
            else:
                base = posixpath.normpath(posixpath.join(posixpath.dirname(path), module))
                tries = [base + e for e in ("", ".js", ".ts", ".tsx", ".jsx", ".mjs", "/index.js", "/index.ts")]
                hit = next((t for t in tries if t in paths), None)
                if not hit and f["lang"] in ("c", "cpp"):
                    hit = next((p for p in by_stem.get(posixpath.splitext(posixpath.basename(module))[0], [])
                                if posixpath.basename(p) == posixpath.basename(module)), None)
            (targets if hit else outside).add(hit or module)
            if not hit:  # os.Open() is the library's, whatever the project defines
                parts = re.split(r"[.\\]", module) if f["lang"] in ("java", "csharp", "php") else posixpath.basename(module).split(".")[:1]
                names[i["alias"] or parts[-1]] = (None, None)
        f["imports"] = sorted(targets - {path})
        f["outside"] = sorted(outside)
        out[path] = names
    return out


def link_calls(db, sources, imports):
    """Match calls to routines. An edge is "sure" when imports or scope settle it, otherwise "likely"."""
    by_id = {r["id"]: r for r in db["routines"]}
    last, family = defaultdict(list), {}
    for f in db["files"]:
        family[f["path"]] = {"typescript": "javascript", "cpp": "c"}.get(f["lang"], f["lang"])
    for r in db["routines"]:
        last[r["name"].split("@")[0].split(".")[-1]].append(r)
    classes = defaultdict(list)
    for t in db["types"]:
        classes[t["name"].split(".")[-1]].append(t)

    def member(file, name):
        """A function, or the constructor of a class, by its name in one file."""
        short = name.split(".")[-1]
        for tail in (name, f"{name}.__init__", f"{name}.{short}", f"{name}.constructor", f"{name}.__construct"):
            if f"{file}::{tail}" in by_id:
                return f"{file}::{tail}"

    def resolve(r, call):
        file, new = r["file"], call.startswith("new ")
        call = call.removeprefix("new ")
        head, _, tail = call.rpartition(".")
        first = call.split(".")[0]
        parsed = r["method"] == "parsed"
        if head in ("self", "this", "cls", "super") or (not head and r["class"] and not parsed):
            queue, seen = [(file, r["class"])], set()
            while queue:
                f, c = queue.pop(0)
                if not c or (f, c) in seen:
                    continue
                seen.add((f, c))
                if f"{f}::{c}.{tail}" in by_id:
                    return f"{f}::{c}.{tail}", "sure"
                for t in classes.get(c.split(".")[-1], []):
                    if t["file"] == f:
                        queue += [(x["file"], x["name"]) for b in t["bases"] for x in classes.get(b.split(".")[-1], [])]
        if not head:
            scope = r["name"].split("@")[0].split(".")
            for i in range(len(scope), -1, -1):
                if hit := member(file, ".".join([*scope[:i], tail])):
                    return hit, "sure"
        if first in imports[file]:
            target, symbol = imports[file][first]
            if not target:
                return None
            rest = call.split(".")[1:]
            hit = member(target, ".".join(([symbol] if symbol else []) + rest))
            return (hit, "sure") if hit else None
        if head and (hit := member(file, call)):
            return hit, "sure"
        same = [x for x in last.get(tail, []) if family[x["file"]] == family[file]]
        if head or new:  # Type.method() or new Type()
            owner = tail if new else head.split(".")[-1]
            exact = [x for x in same if x["class"] and x["class"].split(".")[-1] == owner]
            if len(exact) == 1:
                return exact[0]["id"], "sure" if new else "likely"
        if parsed and not head:
            return None  # a plain name that is neither local nor imported is a builtin or a variable
        if len(same) == 1 and tail.lower() not in COMMON and (head == "" or same[0]["class"]):
            return same[0]["id"], "likely"
        return None

    edges = {}
    for r in db["routines"]:
        unresolved = []
        for call, line in r["calls"]:
            hit = resolve(r, call)
            if not hit:
                unresolved.append(call)
            else:
                edges.setdefault((r["id"], hit[0]), {"from": r["id"], "to": hit[0], "line": line, "how": hit[1]})
        r["outside_calls"] = sorted(set(unresolved))
    db["edges"] = list(edges.values())


def attach_tables(db, uses):
    for path, line, table, way in uses:
        inside = [r for r in db["routines"] if r["file"] == path and r["line"] <= line <= r["end"]]
        r = min(inside, key=lambda r: r["end"] - r["line"], default=None)
        if r and [table, way] not in r.setdefault("tables", []):
            r["tables"].append([table, way])
    for r in db["routines"]:
        r.setdefault("tables", [])
        r.setdefault("io", [])


def parameter_groups(routines):
    """Parameters that keep travelling together often stand for a type nobody named."""
    sets = [(frozenset(p.strip("*") for p in r["params"]), r["id"]) for r in routines if len(r["params"]) >= 3][:600]
    found = {}
    for i, (a, _) in enumerate(sets):
        for b, _ in sets[i + 1:]:
            if len(common := a & b) >= 3 and common not in found:
                found[common] = [rid for s, rid in sets if common <= s]
    good = [(names, ids) for names, ids in found.items() if len(ids) >= 3]
    good = [g for g in good if not any(g[0] < h[0] and len(h[1]) >= len(g[1]) for h in good)]
    return [{"names": sorted(n), "routines": ids} for n, ids in sorted(good, key=lambda g: (-len(g[0]) * len(g[1]), sorted(g[0])))[:15]]


def file_links(db):
    """{(file, file): number of calls}, with imports counted as at least a link."""
    out = Counter()
    for f in db["files"]:
        for t in f["imports"]:
            out[f["path"], t] += 0
    for e in db["edges"]:
        a, b = e["from"].split("::")[0], e["to"].split("::")[0]
        if a != b:
            out[a, b] += 1
    return dict(out)


def cycles(db):
    """Groups of files that depend on each other in a circle (Tarjan, without recursion)."""
    graph = defaultdict(list)
    for a, b in file_links(db):
        graph[a].append(b)
    index, low, stack, on, out = {}, {}, [], set(), []
    for root in sorted(graph):
        if root in index:
            continue
        work = [(root, iter(graph[root]))]
        index[root] = low[root] = len(index)
        stack.append(root), on.add(root)
        while work:
            node, children = work[-1]
            for child in children:
                if child not in index:
                    index[child] = low[child] = len(index)
                    stack.append(child), on.add(child)
                    work.append((child, iter(graph.get(child, []))))
                    break
                if child in on:
                    low[node] = min(low[node], index[child])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    group = []
                    while True:
                        x = stack.pop()
                        on.discard(x)
                        group.append(x)
                        if x == node:
                            break
                    if len(group) > 1:
                        out.append(sorted(group))
    return out


def history(root):
    """Dates, subjects and most-changed files from git. Author names are left out on purpose."""
    if not os.path.exists(os.path.join(root, ".git")):
        return None

    def git(*args):
        cmd = ["git", "-c", "core.fsmonitor=false", "--no-pager", "-C", root, "log", "--no-show-signature", *args]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=True).stdout
    try:
        rows = [line.split("\t", 2) for line in git("--format=%h%x09%as%x09%s").splitlines()]
        changed = Counter(x for x in git("-n", "2000", "--format=", "--name-only", "--no-ext-diff").splitlines() if x)
    except (OSError, subprocess.SubprocessError):
        return None
    if not rows:
        return None
    return {"commits": len(rows), "first": rows[-1], "latest": [[a, b, redact(c)] for a, b, c in rows[:30]],
            "most_changed": changed.most_common(10)}


def save(db, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)

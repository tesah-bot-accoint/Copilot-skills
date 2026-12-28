"""Extract facts from C-style languages by matching braces and patterns.

This is not a compiler front end. Macros, unusual formatting and generated code can fool it,
so everything found here is labelled "pattern" rather than "parsed".
"""

import re
from bisect import bisect_left, bisect_right


def line_finder(text):
    """A fast function from a position to its line number."""
    breaks = [m.start() for m in re.finditer("\n", text)]
    return lambda i: bisect_left(breaks, i) + 1


KEYWORDS = set("""if for while switch catch return else do try finally new throw typeof sizeof function func await
    using lock foreach synchronized super this constructor case in of delete void instanceof yield elseif echo print
    fixed unchecked checked when isset empty array list unset include require""".split())
GO_KEYWORDS = KEYWORDS | {"go", "defer", "select", "range"}
NEWLINE_ENDS = {"javascript", "typescript", "go"}  # a statement can end without a semicolon
TYPE = re.compile(r"\b(class|struct|interface|enum|trait|record|union)\s+(?:[A-Z][A-Z0-9_]+\s+(?=\w+\s*(?:final\s*)?(?::[^:]|$)))?(\w+)([^()]*)$")
GO_TYPE = re.compile(r"\btype\s+(\w+)\s+(struct|interface)\s*$")
REGEX = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/\w*")
TAIL = r"\s*(?:(?:const|override|noexcept|final|async|throws\s+[\w.,\s]+)\s*)*(?::\s*[^=]+|->\s*[^=]+)?$"


def mask(text, lang):
    """Return (masked, code): both keep positions. masked blanks comments and strings, code only comments."""
    masked, code, strings, line = list(text), list(text), [], line_finder(text)
    i, n, prev = 0, len(text), ""

    def blank(target, a, b):
        for k in range(a, min(b, n)):
            if target[k] not in "\r\n":
                target[k] = " "

    while i < n:
        c, two = text[i], text[i:i + 2]
        if two == "//" or (c == "#" and lang == "php"):
            j = text.find("\n", i)
            j = n if j < 0 else j
            blank(masked, i, j), blank(code, i, j)
            i = j
        elif two == "/*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(masked, i, j), blank(code, i, j)
            i = j
        elif text.startswith('"""', i) and lang in ("java", "csharp"):
            j = text.find('"""', i + 3)
            j = n if j < 0 else j + 3
            strings.append([line(i), text[i + 3:j - 3]])
            blank(masked, i, j)
            i = j
        elif c in "\"'`" and not (c == "'" and lang in ("c", "cpp") and prev.isalnum()):
            verbatim = lang == "csharp" and '@' in text[max(0, i - 2):i]
            j, multi = i + 1, c == "`" or verbatim or lang == "php"
            while j < n and text[j] != c and (multi or text[j] != "\n"):
                j += 2 if text[j] == "\\" and not verbatim and not (c == "`" and lang == "go") else 1
            j = min(j + 1, n)
            strings.append([line(i), text[i + 1:j - 1]])
            blank(masked, i, j)
            prev, i = '"', j
        elif c == "/" and lang in ("javascript", "typescript") and (
                prev in "(,=:[!&|?{};\n" or re.search(r"\breturn\s*$", text[max(0, i - 12):i])) and (
                m := REGEX.match(text, i)):
            blank(masked, i, m.end())
            prev, i = '"', m.end()
        else:
            if not c.isspace():
                prev = c
            i += 1
    return "".join(masked), "".join(code), strings


def close(s, i, end=None):
    """Position just after the bracket that closes the one at s[i]."""
    pairs = {"(": ")", "{": "}", "[": "]"}
    a, b, depth = s[i], pairs[s[i]], 0
    end = len(s) if end is None else end
    for k in range(i, end):
        if s[k] == a:
            depth += 1
        elif s[k] == b:
            depth -= 1
            if not depth:
                return k + 1
    return end


def _header(s, brace):
    """Start of the text that introduces the block opening at `brace`."""
    depth, k = 0, brace - 1
    while k >= 0:
        c = s[k]
        if c in ")]":
            depth += 1
        elif c in "([":
            if not depth:
                break
            depth -= 1
        elif c in ";{}" and not depth:
            break
        k -= 1
    return k + 1


def _params(text, lang):
    out, depth, part = [], 0, ""
    for c in text + ",":
        if c == "," and depth <= 0:
            p = re.sub(r"\s*=.*", "", part, flags=re.S).strip()
            if lang in ("typescript", "go", "javascript"):
                names = re.findall(r"[\w$]+", p.split(":")[0])
                names = names[:1] if lang == "go" else names if p.startswith("{") else names[-1:]
            else:
                names = re.findall(r"\w+", p)[-1:]
            out += [x for x in names if x != "void"]
            part = ""
        else:
            depth += (c in "([{<") - (c in ")]}>")
            part += c
    return out


def _signature(head, lang):
    """(name, params) if this header introduces a named function, else None."""
    h = " ".join(head.split())
    if lang == "go":
        m = re.search(r"\bfunc\s+(?:\(\s*(?:\w+\s+)?\*?(\w+)[^)]*\)\s*)?(\w+)(?:\[[^\]]*\])?\s*\(", h)
        if not m:
            return None
        inside = h[m.end():close(h, m.end() - 1) - 1]
        return (f"{m[1]}." if m[1] else "") + m[2], _params(inside, lang)
    if lang in ("javascript", "typescript", "php"):
        m = re.search(r"\bfunction\b\s*[*&]?\s*([\w$]+)\s*(?:<[^>]*>)?\s*\(", h)
        if m:
            return m[1], _params(h[m.end():close(h, m.end() - 1) - 1], lang)
    if lang in ("javascript", "typescript"):
        m = re.search(r"([\w$.]+)\s*(?::[^=]+)?[=:]\s*(?:async\s+)?(?:function\s*\*?\s*[\w$]*\s*)?"
                      r"(\((?:[^()]|\([^()]*\))*\)|[\w$]+)\s*(?::[^=]+)?(?:=>)?$", h)
        if m and (h.endswith("=>") or "function" in h):
            return m[1].split(".")[-1], _params(m[2].strip("()"), lang)
        if h.endswith("=>") or re.search(r"\bfunction\b", h):
            return None
    # name(params) followed by nothing but modifiers; an initializer list may follow in C++
    if lang in ("c", "cpp"):
        h = re.sub(r"(\))\s*:\s*\w+[({].*$", r"\1", h)
    for m in re.finditer(r"([~\w$:]+)\s*\(", h):
        end = close(h, m.end() - 1)
        name = m[1].split("::")[-1]
        before = h[:m.start()].rstrip()
        if (re.match(TAIL, h[end:]) and (name not in KEYWORDS or name == "constructor")
                and not re.search(r"(?:[=.]|\b(?:new|return|else))$", before)):
            owner = m[1].split("::")[-2] + "." if "::" in m[1] and m[1].split("::")[-2] else ""
            return owner + name, _params(h[m.end():end - 1], lang)
    return None


class _Flow:
    """A small statement parser that builds the flow tree every language shares. See facts.py."""

    def __init__(self, masked, code, lang):
        self.s, self.code, self.lang, self.line = masked, code, lang, line_finder(masked)

    def text(self, a, b):
        return " ".join(self.code[a:b].split())

    def skip(self, i, end):
        while i < end and (self.s[i].isspace() or self.s[i] == ";"):
            i += 1
        return i

    def skip_space(self, i, end):
        while i < end and self.s[i].isspace():
            i += 1
        return i

    def block(self, i, end):
        out = []
        while (i := self.skip(i, end)) < end:
            steps, j = self.statement(i, end)
            out += steps
            i = max(j, i + 1)
        return out

    def condition(self, i, end):
        """(text, position after). Go writes conditions without brackets."""
        i = self.skip(i, end)
        if self.lang == "go" or i >= end or self.s[i] != "(":
            j = self.s.find("{", i, end)
            j = end if j < 0 else j
            return self.text(i, j), j
        j = close(self.s, i, end)
        return self.text(i + 1, j - 1), j

    def statement(self, i, end):
        i = self.skip(i, end)
        if i >= end:
            return [], end
        s, n = self.s, self.line(i)
        if s[i] == "{":
            j = close(s, i, end)
            return self.block(i + 1, j - 1), j
        m = re.compile(r"[A-Za-z_]\w*").match(s, i, end)
        word = m[0] if m else ""
        if word in ("if", "elseif"):
            cond, j = self.condition(m.end(), end)
            then, j = self.statement(j, end)
            k, other = self.skip(j, end), []
            if e := re.compile(r"else\b|elseif\b").match(s, k, end):
                other, j = self.statement(k if e[0] == "elseif" else e.end(), end)
            return [["if", n, cond, then, other]], j
        if word in ("while", "for", "foreach"):
            cond, j = self.condition(m.end(), end)
            body, j = self.statement(j, end)
            return [["loop", n, f"{word} {cond}".strip(), body]], j
        if word == "do":
            body, j = self.statement(m.end(), end)
            k = self.skip(j, end)
            cond = ""
            if s.startswith("while", k):
                cond, j = self.condition(k + 5, end)
            return [*body, ["loop", n, f"repeat while {cond}", body]], j
        if word == "try":
            j = self.skip(m.end(), end)
            if s[j:j + 1] == "(":
                j = close(s, j, end)
            body, j = self.statement(j, end)
            handlers, last = [], []
            while c := re.compile(r"\s*(catch|finally)\b").match(s, j, end):
                k, cond = c.end(), ""
                if c[1] == "catch" and s[(p := self.skip(k, end)):p + 1] == "(":
                    cond, k = self.condition(k, end)
                part, j = self.statement(k, end)
                if c[1] == "catch":
                    handlers.append([cond or "any error", part])
                else:
                    last = part
            return [["try", n, body, handlers], *last], j
        if word == "switch":
            cond, j = self.condition(m.end(), end)
            j = self.skip(j, end)
            stop = close(s, j, end) if s[j:j + 1] == "{" else j
            return [["switch", n, cond, self.cases(j + 1, stop - 1)]], stop
        j = self.simple_end(i, end)
        text = self.text(i, j).rstrip(";")
        if word in ("return", "throw", "panic"):
            return [["exit", n, text]], j
        if word in ("break", "continue"):
            return [[word, n]], j
        return ([["do", n, text]] if text else []), j

    def cases(self, i, end):
        marks, depth = [], 0
        for m in re.compile(r"[{}()]|\b(?:case\b|default\s*(?=:|->))").finditer(self.s, i, end):
            if m[0] in "{(":
                depth += 1
            elif m[0] in "})":
                depth -= 1
            elif not depth:
                marks.append(m.start())
        out = []
        for a, b in zip(marks, marks[1:] + [end]):
            m = re.compile(r"(?::(?!:))|->").search(self.s, a, b)
            cut = m or None
            label = re.sub(r"^case\s+", "", self.text(a, cut.start() if cut else b))
            out.append([label, self.block(cut.end(), b) if cut else []])
        return out

    def simple_end(self, i, end):
        s, k = self.s, i
        while k < end:
            if s[k] in "({[":
                k = close(s, k, end)
                continue
            if s[k] == ";":
                return k + 1
            if s[k] == "\n" and self.lang in NEWLINE_ENDS:
                before, after = s[i:k].rstrip(), s[(p := self.skip_space(k, end)):p + 1]
                if before and before[-1] not in "=+-*/%&|,.?:<(" and after not in tuple(".?:+*/%&|,=<"):
                    return k
            k += 1
        return end


def _fields(body, code, lang):
    """Field declarations directly inside a type body."""
    flat, depth = [], 0
    for m, c in zip(body, code):
        if m == "}":
            depth -= 1
        # A closed inner block ends the member, except a C# { get; set; } property.
        flat.append(c if depth == 0 and m not in "{}" else "\n" if m == "\n" else "\x00" if m in "{}" else " ")
        if m == "{":
            depth += 1
    out = []
    pieces = re.split(r"[;\n]" if lang in ("typescript", "javascript", "go") else r";|\x00\s*\x00|\x00", "".join(flat))
    for p in pieces:
        p = " ".join(re.sub(r"@\w+(\([^)]*\))?|\[[A-Z]\w*[^\]]*\]|\x00", " ", p).split())
        p = re.sub(r"^((public|private|protected)\s*:\s*)+", "", p)
        p = re.sub(r"\s*=\s*[\w.\"'-]+(?=\s*,)", "", p)  # int x = 3, y;
        head = re.sub(r"\s*=.*", "", p).strip()
        if not head or "(" in head or re.match(r"(return|case|using|import|friend|typedef|package|use)\b", head) or (
                lang != "c" and re.search(r"\b(class|interface|enum|struct|record|namespace|trait)\s+\w+", head)):
            continue
        if lang in ("typescript", "javascript"):
            m = re.match(r"(?:(?:public|private|protected|readonly|static|declare)\s+)*([\w$#]+)[?!]?\s*(?::\s*(.+?),?)?$", head)
            name, kind = (m[1], m[2] or "") if m else (None, None)
        elif lang == "go":
            m = re.match(r"(\w+)\s+([\w.*\[\]]+)", head)
            name, kind = (m[1], m[2]) if m else (None, None)
        else:
            mods = r"(?:(?:public|private|protected|internal|static|final|readonly|const|volatile|transient|mutable|var|unsigned)\s+)*"
            m = re.match(mods + r"([?\w:.<>,\s*&\[\]]*?)[\s*&]*\$?(\w+)(?:\s*\[[^\]]*\])*$", head)
            name, kind = (m[2], m[1].strip()) if m and (m[1].strip() or lang == "php") else (None, None)
        if name and not (kind and not re.search(r"\w", kind)):
            several = re.match(r"([\w:.]+)\s+([\w\s,*]+),$", kind or "")  # int x, y;
            if several:
                out += [{"name": x.strip(" *"), "type": several[1]} for x in several[2].split(",")]
                kind = several[1]
            out.append({"name": name, "type": kind})
    return out


def _plain(s):
    """Drop generic arguments, innermost first."""
    while (shorter := re.sub(r"<[^<>]*>", "", s)) != s:
        s = shorter
    return s


def _bases(rest, lang):
    rest = _plain(rest)
    if lang in ("c", "cpp", "csharp"):
        rest = rest.split(":", 1)[1] if ":" in rest else ""
        rest = re.split(r"\bwhere\b", rest)[0]
    return [w for w in re.findall(r"[\w.]+", rest) if w not in (
        "extends", "implements", "public", "private", "protected", "virtual", "final", "permits")]


def _imports(code, lang):
    if lang in ("javascript", "typescript"):
        found = re.findall(r"(?:\bfrom|\bimport|\brequire\s*\(|\bimport\s*\()\s*['\"]([^'\"]+)['\"]", code)
    elif lang in ("c", "cpp"):
        found = re.findall(r"^\s*#\s*include\s*[\"<]([^\">]+)[\">]", code, re.M)
    elif lang == "go":
        found = re.findall(r"^\s*import\s+(?:\w+\s+)?\"([^\"]+)\"", code, re.M)
        for group in re.findall(r"^\s*import\s*\(([^)]*)\)", code, re.M):
            found += re.findall(r"\"([^\"]+)\"", group)
    elif lang == "php":
        found = re.findall(r"\b(?:require|include)(?:_once)?\s*\(?\s*['\"]([^'\"]+)['\"]", code)
        found += re.findall(r"^\s*use\s+([\w\\]+)", code, re.M)
    else:
        found = re.findall(r"^\s*(?:import|using)\s+(?:static\s+)?([\w.*]+)\s*;", code, re.M)
    return [{"module": m, "name": None, "alias": None} for m in dict.fromkeys(found)]


def extract(path, text, lang):
    masked, code, strings = mask(text, lang)
    if lang in ("c", "cpp"):  # preprocessor lines are not statements
        masked = re.sub(r"^[ \t]*#(?:\\\r?\n|[^\n])*", lambda m: re.sub(r"[^\r\n]", " ", m[0]), masked, flags=re.M)
    f = _Flow(masked, code, lang)
    types, found = [], []  # found: (start, body start, body end, name, params, flow or None)

    for m in re.finditer(r"\{", masked):
        i = m.start()
        a = _header(masked, i)
        head = masked[a:i]
        if not head.strip():
            continue
        start, end = a + len(head) - len(head.lstrip()), close(masked, i)
        t = GO_TYPE.search(head) if lang == "go" else TYPE.search(head)
        if t and lang != "go" and "=" in _plain(t[3]).replace("=>", ""):
            continue  # struct point p = {...} is a value, not a type
        if t:
            kind, name, rest = (t[2], t[1], "") if lang == "go" else (t[1], t[2], t[3])
            types.append({"name": name, "kind": kind, "line": f.line(start), "bases": _bases(rest, lang), "_span": (i, end),
                          "fields": [] if kind == "enum" else _fields(masked[i + 1:end - 1], code[i + 1:end - 1], lang)})
        elif sig := _signature(head, lang):
            found.append((start, i + 1, end - 1, *sig))
    if lang in ("javascript", "typescript"):  # const double = x => x * 2
        for m in re.finditer(r"\b(?:const|let|var)\s+([\w$]+)\s*=\s*(?:async\s*)?(\([^()]*\)|[\w$]+)\s*=>\s*(?=[^\s{])", masked):
            found.append((m.start(), m.end(), f.simple_end(m.end(), len(masked)), m[1], _params(m[2].strip("()"), lang)))
    found.sort()

    starts = [x[0] for x in found]

    def in_header(i):
        k = bisect_right(starts, i) - 1
        return k >= 0 and i < found[k][1]

    def calls(a, b):
        out, keywords = [], GO_KEYWORDS if lang == "go" else KEYWORDS
        for m in re.compile(r"(\bnew\s+)?((?:[\w$]+(?:\.|->|::|\?\.))*)([\w$]+)\s*(?:<[\w,\s]*>)?\(").finditer(masked, a, b):
            if m[3] in keywords or in_header(m.start()):
                continue
            base = re.sub(r"->|::|\?\.", ".", m[2]).lstrip("$")
            out.append([("new " if m[1] else "") + base + m[3], f.line(m.start())])
        return out

    routines = []
    for start, a, b, name, params in found:
        owner = max((t for t in types if t["_span"][0] < start < t["_span"][1]), key=lambda t: t["_span"][0], default=None)
        outer = [x for x in found if x[1] <= start and b <= x[2] and x[0] != start]
        inner = [x for x in found if a <= x[0] and x[2] <= b and x[0] != start]
        cls = owner["name"] if owner else name.rpartition(".")[0] or None
        full = f"{owner['name']}.{name}" if owner else name
        if outer and not (owner and owner["_span"][0] > outer[-1][0]):
            full = f"{outer[-1][3]}.{name}"
        mine = [c for c in calls(a, b) if not any(f.line(x[1]) <= c[1] <= f.line(x[2]) and x[1] != a for x in inner)]
        routines.append({"name": full, "class": cls, "line": f.line(start), "end": f.line(b), "params": params, "doc": "",
                         "calls": mine, "flow": f.block(a, b)})
    if lang in ("javascript", "typescript", "php"):  # code that runs when the file loads
        rest = list(masked)
        for s, _, b, *_ in found:
            rest[s:b + 1] = [c if c == "\n" else " " for c in masked[s:b + 1]]
        for t in types:
            a, b = t["_span"]
            head = _header(masked, a)
            rest[head:b] = [c if c == "\n" else " " for c in masked[head:b]]
        g = _Flow("".join(rest), code, lang)
        top = [s for s in g.block(0, len(masked)) if not (s[0] == "do" and re.match(r"(import|export|use|const \w+ = require)\b", s[2]))]
        spans = [(f.line(s), f.line(b)) for s, _, b, *_ in found]
        loose = [c for c in calls(0, len(masked)) if not any(x <= c[1] <= y for x, y in spans) and c[0] != "require"]
        if loose:
            routines.append({"name": "<module>", "class": None, "line": 1, "end": max(1, len(text.splitlines())),
                             "params": [], "doc": "", "calls": loose, "flow": top})
    for t in types:
        del t["_span"]
    return {"routines": routines, "types": types, "imports": _imports(code, lang), "strings": strings, "masked": masked,
            "entry": any(r["name"].split(".")[-1] in ("main", "Main") for r in routines)}

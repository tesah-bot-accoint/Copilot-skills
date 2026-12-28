"""Extract facts from Python source with the standard parser. The code is never imported or run."""

import ast
import io
import tokenize

STRING_TOKENS = {tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", -1)}


def mask(text):
    """Blank out comments and strings, keeping every character position."""
    lines = [list(line) for line in text.splitlines(keepends=True)]
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type != tokenize.COMMENT and tok.type not in STRING_TOKENS:
            continue
        (r1, c1), (r2, c2) = tok.start, tok.end
        for r in range(r1, min(r2, len(lines)) + 1):
            line = lines[r - 1]
            for c in range(c1 if r == r1 else 0, min(c2 if r == r2 else len(line), len(line))):
                if line[c] not in "\r\n":
                    line[c] = " "
    return "".join("".join(line) for line in lines)


def _src(node):
    return " ".join(ast.unparse(node).split())


def _is_doc(s):
    return isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str)


def flow(body):
    """Turn statements into the flow tree that every language shares. See facts.py."""
    out = []
    for s in body:
        n = s.lineno
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom,
                          ast.Pass, ast.Global, ast.Nonlocal)) or _is_doc(s):
            continue
        if isinstance(s, ast.If):
            out.append(["if", n, _src(s.test), flow(s.body), flow(s.orelse)])
        elif isinstance(s, ast.While):
            out += [["loop", n, "while " + _src(s.test), flow(s.body)], *flow(s.orelse)]
        elif isinstance(s, (ast.For, ast.AsyncFor)):
            out += [["loop", n, f"for {_src(s.target)} in {_src(s.iter)}", flow(s.body)], *flow(s.orelse)]
        elif isinstance(s, (ast.With, ast.AsyncWith)):
            out += [["do", n, "with " + ", ".join(_src(i) for i in s.items)], *flow(s.body)]
        elif isinstance(s, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            handlers = [[_src(h.type) if h.type else "any error", flow(h.body)] for h in s.handlers]
            out += [["try", n, flow(s.body) + flow(s.orelse), handlers], *flow(s.finalbody)]
        elif isinstance(s, ast.Match):
            cases = [[_src(c.pattern) + (f" if {_src(c.guard)}" if c.guard else ""), flow(c.body)] for c in s.cases]
            out.append(["switch", n, _src(s.subject), cases])
        elif isinstance(s, (ast.Return, ast.Raise)):
            out.append(["exit", n, _src(s)])
        elif isinstance(s, (ast.Break, ast.Continue)):
            out.append([type(s).__name__.lower(), n])
        else:
            out.append(["do", n, _src(s)])
    return out


def _own(nodes):
    """Walk nodes without entering nested functions or classes, which are recorded on their own."""
    stack = list(nodes)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            stack += node.decorator_list
            continue
        yield node
        stack += ast.iter_child_nodes(node)


def _calls(nodes):
    out = []
    for n in _own(nodes):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                out.append([f.id, n.lineno])
            elif isinstance(f, ast.Attribute):
                base = _src(f.value) if isinstance(f.value, (ast.Name, ast.Attribute)) else ""
                out.append([f"{base}.{f.attr}", n.lineno])
    return sorted(out, key=lambda c: c[1])


def extract(path, text):
    tree = ast.parse(text)
    routines, types, imports, strings = [], [], [], []

    def routine(name, cls, node, body, params, doc):
        routines.append({
            "name": name, "class": cls, "line": node.lineno if node else 1,
            "end": node.end_lineno if node else max(1, len(text.splitlines())), "params": params, "doc": doc,
            "calls": _calls(body), "flow": flow(body)})

    def visit(body, prefix, cls):
        for s in body:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
                a = s.args
                params = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs] + [
                    x.arg for x in (a.vararg, a.kwarg) if x]
                doc = (ast.get_docstring(s) or "").strip().split("\n")[0]
                name = prefix + s.name
                routine(name, cls, s, s.body, [p for p in params if p not in ("self", "cls")], doc)
                visit(s.body, name + ".", cls)
            elif isinstance(s, ast.ClassDef):
                types.append({"name": prefix + s.name, "kind": "class", "line": s.lineno,
                              "bases": [_src(b) for b in s.bases], "fields": _fields(s)})
                visit(s.body, prefix + s.name + ".", prefix + s.name)
            else:
                for part in ("body", "orelse", "finalbody"):
                    visit(getattr(s, part, None) or [], prefix, cls)
                for h in getattr(s, "handlers", []):
                    visit(h.body, prefix, cls)

    visit(tree.body, "", None)
    if _calls(tree.body) or any(step[0] != "do" for step in flow(tree.body)):
        routine("<module>", None, None, tree.body, [], (ast.get_docstring(tree) or "").split("\n")[0])

    in_fstring = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports += [{"module": a.name, "name": None, "alias": a.asname or a.name.split(".")[0],
                         "bound": a.name if a.asname else a.name.split(".")[0]} for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            imports += [{"module": "." * n.level + (n.module or ""), "name": a.name, "alias": a.asname or a.name}
                        for a in n.names]
        elif isinstance(n, ast.JoinedStr):
            in_fstring.update(id(v) for v in n.values)
            strings.append([n.lineno, "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)])
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in in_fstring:
            strings.append([n.lineno, n.value])
    guard = any(isinstance(s, ast.If) and "__name__" in _src(s.test) for s in tree.body)
    return {"routines": routines, "types": types, "imports": imports, "strings": strings, "masked": mask(text),
            "entry": guard or path.endswith("__main__.py")}


def _fields(cls):
    found = {}
    for s in cls.body:
        if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name):
            found[s.target.id] = _src(s.annotation)
        elif isinstance(s, ast.Assign):
            for t in s.targets:
                if isinstance(t, ast.Name):
                    found.setdefault(t.id, _src(s.value.func) if isinstance(s.value, ast.Call) else "")
    for n in ast.walk(cls):
        targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
        for t in targets:
            for x in t.elts if isinstance(t, (ast.Tuple, ast.List)) else [t]:
                if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self":
                    kind = _src(n.annotation) if isinstance(n, ast.AnnAssign) else ""
                    found[x.attr] = found.get(x.attr) or kind
    return [{"name": k, "type": v} for k, v in found.items()]

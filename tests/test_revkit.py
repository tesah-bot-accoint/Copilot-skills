"""Tests for the reverse-engineer plugin. Run from the repo root: python3 -m unittest discover -s tests"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVKIT = ROOT / "plugins" / "reverse-engineer" / "skills" / "reverse-engineer" / "revkit"

SHOP = {
    "shop/__init__.py": "",
    "shop/store.py": '''import sqlite3

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)

    def save(self, customer_id, total, currency):
        self.db.execute("INSERT INTO orders (customer_id, total) VALUES (?, ?)", (customer_id, total))

    def totals(self, customer_id):
        return self.db.execute("SELECT total FROM orders WHERE customer_id = ?", (customer_id,)).fetchall()
''',
    "shop/pricing.py": '''"""Prices."""
def discount(total, member):
    """Work out the discount."""
    if total <= 0:
        raise ValueError("empty order")
    if member and total > 100:
        return total * 0.1
    return 0

def tax(customer_id, total, currency): return total
def receipt(customer_id, total, currency): return f"{customer_id} {total} {currency}"
''',
    "app.py": '''from pathlib import Path
from shop.pricing import discount
from shop.store import Store

password = "hunter2-is-secret"

def main():
    open("ran.txt", "w")  # must never happen during a scan
    store = Store("shop.db")
    print(discount(120, True))

if __name__ == "__main__":
    main()
''',
    "schema.sql": '''-- CREATE TABLE ghost (id INT);
CREATE TABLE customers (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, total NUMERIC(10, 2));
CREATE TABLE vip (customer_id INTEGER PRIMARY KEY REFERENCES customers(id), level INT);
''',
    ".env": "TOKEN=do-not-read-me",
}


def run(*args):
    return subprocess.run([sys.executable, str(REVKIT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


class RevkitTest(unittest.TestCase):
    def project(self, files):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        return root

    def scan(self, files):
        root = self.project(files)
        out = run("scan", root)
        self.assertEqual(out.returncode, 0, out.stderr)
        db = json.loads((root / "reverse-engineering/generated/program.json").read_text(encoding="utf-8"))
        return root, db, {r["id"]: r for r in db["routines"]}

    def test_python_project(self):
        root, db, rs = self.scan(SHOP)
        edges = {(e["from"], e["to"]): e["how"] for e in db["edges"]}
        self.assertEqual(edges["app.py::main", "shop/pricing.py::discount"], "sure")
        self.assertEqual(edges["app.py::main", "shop/store.py::Store.__init__"], "sure")
        self.assertEqual(rs["shop/pricing.py::discount"]["decisions"], 2)
        self.assertEqual(rs["shop/store.py::Store.save"]["tables"], [["orders", "out"]])
        self.assertEqual(rs["shop/store.py::Store.totals"]["tables"], [["orders", "in"]])
        self.assertEqual([io[:2] for io in rs["app.py::main"]["io"]], [["files", "out"], ["console", "out"]])
        self.assertEqual(db["groups"][0]["names"], ["currency", "customer_id", "total"])

    def test_nothing_is_run_and_secrets_stay_out(self):
        root, db, _ = self.scan(SHOP)
        self.assertFalse((root / "ran.txt").exists())
        self.assertIn("may hold a hard-coded secret", [x["why"] for x in db["leads"]])
        for f in (root / "reverse-engineering").rglob("*.*"):
            text = f.read_text(encoding="utf-8")
            self.assertNotIn("hunter2", text)
            self.assertNotIn("do-not-read-me", text)

    def test_database_model(self):
        _, db, _ = self.scan(SHOP)
        tables = {t["name"]: t for t in db["tables"]}
        self.assertEqual(set(tables), {"customers", "orders", "vip"})
        self.assertEqual(tables["customers"]["unique"], [["email"]])
        self.assertEqual([(x["to"], x["declared"]) for x in tables["orders"]["links"]], [("customers", False)])
        self.assertEqual([(x["to"], x["declared"]) for x in tables["vip"]["links"]], [("customers", True)])
        self.assertIn("kind of customers", tables["vip"]["general"][0])

    def test_odd_columns_do_not_break_the_diagram(self):
        root, db, _ = self.scan({"a.sql": "CREATE TABLE t (id INT PRIMARY KEY, note VARCHAR(9),2, [2fa] INT);"})
        self.assertEqual([c["name"] for c in db["tables"][0]["columns"]], ["id", "note", "2fa"])
        self.assertIn("INT n2fa", (root / "reverse-engineering/generated/07-data-structures.md").read_text(encoding="utf-8"))

    def test_brace_languages(self):
        _, db, rs = self.scan({
            "Shape.java": '''public class Shape extends Base<Map<String, Integer>> implements Drawable {
  private int width = 3, height;
  static class Inner { int depth; }
  // void ghost() { }
  public Shape(int w) { this.width = w; }
  int area(int scale) { if (scale > 1) { return grow(scale); } else return 0; }
  private int grow(int n) { String s = "if (x) {"; for (int i = 0; i < n; i++) { n += i; } return n; }
}''',
            "a.js": "import { twice } from './b.js'\nconst go = async (x) => {\n  if (/[{/]/.test(x)) return twice(x)\n  return `${x} {`\n}\ngo(1)\n",
            "b.js": "export const twice = n => n * 2\n",
            "m.go": "package m\nimport \"os\"\ntype Box struct {\n\tSize int\n}\nfunc (b *Box) Open(name string) error {\n\tif b.Size > 0 {\n\t\treturn nil\n\t}\n\t_, err := os.Open(name)\n\treturn err\n}\n",
            "t.ts": "interface Pair<A = string, B = Map<A, number>> extends Base<A> {\n  left: A\n  right?: B\n}\n",
            "k.cpp": "struct API_X Node : public Base { int v, w; };\nNode::Node(int a) : v(a), w(0) { helper(a); }\nstatic void helper(int a) { switch (a) { case 1: puts(\"1\"); break; default: break; } }\n",
            "p.php": "<?php\nclass Mail { private string $to; function send($to, $body = 'x') { if (!$to) { throw new Exception('no'); } $this->log($body); } function log($m) { echo $m; } }\n",
            "C.cs": "class C : IThing { public int Size { get; set; } public async Task Run(bool dry) { if (dry) return; await Go(); } Task Go() { return null; } }\n",
        })
        edges = {(e["from"].split("::")[1], e["to"].split("::")[1]) for e in db["edges"]}
        self.assertLessEqual({("Shape.area", "Shape.grow"), ("go", "twice"), ("<module>", "go"), ("Node.Node", "helper"),
                              ("Mail.send", "Mail.log"), ("C.Run", "C.Go")}, edges)
        self.assertNotIn(("Box.Open", "Box.Open"), edges)  # os.Open belongs to the library
        types = {t["name"]: t for t in db["types"]}
        self.assertEqual([f["name"] for f in types["Pair"]["fields"]], ["left", "right"])
        self.assertEqual(types["Shape"]["bases"], ["Base", "Drawable"])
        self.assertEqual([f["name"] for f in types["Shape"]["fields"]], ["width", "height"])
        self.assertEqual([f["name"] for f in types["Node"]["fields"]], ["v", "w"])
        self.assertEqual([f["name"] for f in types["C"]["fields"]], ["Size"])
        self.assertEqual(rs["p.php::Mail.send"]["params"], ["to", "body"])
        self.assertEqual(rs["m.go::Box.Open"]["io"][0][:2], ["files", "in"])
        self.assertEqual(rs["Shape.java::Shape.grow"]["decisions"], 1)
        self.assertNotIn("Shape.java::Shape.ghost", rs)

    def test_show(self):
        root, *_ = self.scan(SHOP)
        out = run("show", root, "discount").stdout
        self.assertIn("| 7 | `member and total > 100` | `return total * 0.1` |", out)
        self.assertIn('-->|"yes"|', out)
        self.assertIn("`main` `app.py:7` (sure)", out)

    def finish(self, root):
        """Fill in every draft the way Copilot would."""
        docs = root / "reverse-engineering"
        for name in ("overview.md", "requirements.md", "design.md", "history.md"):
            text = (docs / name).read_text(encoding="utf-8")
            text = text.replace("| TODO | TODO `file:line` | TODO |", "| Rejects empty orders | `shop/pricing.py:4-5` | high |")
            (docs / name).write_text(re.sub(r"TODO.*", "This part applies the discount rules.", text), encoding="utf-8")
        return docs

    def test_review_accepts_finished_documents(self):
        root, *_ = self.scan(SHOP)
        self.assertIn("TODO left", run("review", root).stdout)
        self.finish(root)
        out = run("review", root)
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_review_catches_bad_evidence_gaps_and_stale_code(self):
        root, *_ = self.scan(SHOP)
        docs = self.finish(root)
        req = docs / "requirements.md"
        good = req.read_text(encoding="utf-8")
        for bad, message in (("`shop/pricing.py:999`", "but the file has"), ("`gone.py:1`", "not in the project"), ("no source", "no `file:line` evidence")):
            req.write_text(good.replace("`shop/pricing.py:4-5`", bad, 1), encoding="utf-8")
            out = run("review", root)
            self.assertEqual(out.returncode, 1)
            self.assertIn(message, out.stdout)
        req.write_text(good, encoding="utf-8")
        design = docs / "design.md"
        design.write_text(design.read_text(encoding="utf-8").replace("## `app.py`", "## `other`"), encoding="utf-8")
        self.assertIn("no section for app.py", run("review", root).stdout)
        (root / "app.py").write_text("x = 1\n", encoding="utf-8")
        self.assertIn("the code changed since the last scan (app.py)", run("review", root).stdout)

    def test_rescan_keeps_written_documents_and_ignores_its_own_output(self):
        root, first, _ = self.scan(SHOP)
        (root / "reverse-engineering/overview.md").write_text("mine", encoding="utf-8")
        self.assertEqual(run("scan", root).returncode, 0)
        self.assertEqual((root / "reverse-engineering/overview.md").read_text(encoding="utf-8"), "mine")
        again = json.loads((root / "reverse-engineering/generated/program.json").read_text(encoding="utf-8"))
        self.assertEqual(first, again)

    def test_broken_and_unsupported_files_are_reported(self):
        _, db, _ = self.scan({"ok.py": "x = 1\n", "bad.py": "def (:\n", "old.cbl": "MOVE A TO B.\n", "cut.js": "function f( { if (a { '\n"})
        self.assertLessEqual({"bad.py", "old.cbl"}, {x["path"] for x in db["not_analysed"]})

    def test_usage_errors(self):
        root = self.project({"notes.txt": "hello"})
        self.assertIn("found no source files", run("scan", root).stderr)
        self.assertIn("Run scan first", run("review", root).stderr)
        self.assertEqual(run("scan", root, "--out", root).returncode, 2)


if __name__ == "__main__":
    unittest.main()

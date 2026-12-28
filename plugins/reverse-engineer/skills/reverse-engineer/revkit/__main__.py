#!/usr/bin/env python3
"""Recover a program's design from its source code.

  revkit scan PROJECT            read the code, write the facts, and start the documents
  revkit show PROJECT ROUTINE    everything known about one routine
  revkit review PROJECT          check the finished documents against the code

It reads the project and writes only to the output folder (default: PROJECT/reverse-engineering).
The project's code is never run, and nothing is sent anywhere. Needs Python 3.10 or newer.
"""

import argparse
import json
import os
import sys

sys.dont_write_bytecode = True

import facts  # noqa: E402
import render  # noqa: E402
from review import review  # noqa: E402


def load(output):
    try:
        with open(os.path.join(output, "generated", "program.json"), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        sys.exit(f"revkit: no scan in {output}. Run scan first.")


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.rstrip() + "\n")


def scan(root, output):
    db = facts.scan(root, output)
    if not db["files"]:
        sys.exit("revkit: found no source files in a supported language "
                 "(Python, JavaScript, TypeScript, Java, C, C++, C#, Go, PHP, SQL).")
    generated = os.path.join(output, "generated")
    os.makedirs(generated, exist_ok=True)
    facts.save(db, os.path.join(generated, "program.json"))
    for name, text in render.documents(db).items():
        write(os.path.join(generated, name), text)
    started = []
    for name, text in render.drafts(db).items():
        path = os.path.join(output, name)
        if not os.path.exists(path):  # never overwrite what a person or Copilot wrote
            write(path, text)
            started.append(name)
    print(f"Scanned {len(db['files'])} files: {len(db['routines'])} routines, {len(db['types'])} types, "
          f"{len(db['tables'])} tables, {len(db['edges'])} calls between routines.")
    if db["not_analysed"]:
        print(f"Not analysed: {len(db['not_analysed'])} files. See generated/01-information.md.")
    print(f"Facts: {generated}")
    print(f"To write: {', '.join(started)} in {output}" if started else "Existing documents were left as they are.")


def show(root, output, wanted):
    db = load(output)
    rs = db["routines"]
    hits = [r for r in rs if wanted in (r["id"], r["name"])] or [r for r in rs if r["name"].split(".")[-1] == wanted] or [
        r for r in rs if wanted.lower() in r["id"].lower()]
    if not hits:
        sys.exit(f"revkit: no routine matches {wanted!r}")
    if len(hits) > 1:
        print("Several routines match. Use the full id of one:")
        print("\n".join(f"  {r['id']}" for r in hits[:30]))
        return 1
    path = os.path.join(root, *hits[0]["file"].split("/"))
    if not os.path.isfile(path):
        sys.exit(f"revkit: {hits[0]['file']} is gone. Scan again.")
    with open(path, "rb") as f:
        if facts.digest(f.read()) != next(x["sha"] for x in db["files"] if x["path"] == hits[0]["file"]):
            print("Warning: this file changed since the last scan, so line numbers may be off. Scan again.\n")
    print(render.show(db, hits[0], root))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="revkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["scan", "show", "review"])
    p.add_argument("project")
    p.add_argument("routine", nargs="?")
    p.add_argument("--out", help="output folder")
    a = p.parse_args(argv)
    if not os.path.isdir(a.project):
        p.error(f"not a folder: {a.project}")
    if (a.command == "show") != bool(a.routine):
        p.error("show needs a routine name" if a.command == "show" else f"{a.command} takes only a project")
    root = os.path.realpath(a.project)
    output = os.path.realpath(a.out or os.path.join(root, "reverse-engineering"))
    if output == root or root.startswith(output + os.sep):
        p.error("--out must not be the project folder or a folder that contains it")
    if a.command == "scan":
        return scan(root, output)
    if a.command == "show":
        return show(root, output, a.routine)
    problems, notes = review(load(output), root, output)
    for x in problems:
        print(f"PROBLEM  {x}")
    for x in notes:
        print(f"NOTE     {x}")
    print(f"{len(problems)} problem(s). " + ("" if problems else "The documents are complete and their evidence exists. ")
          + "This does not check whether each statement is true.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

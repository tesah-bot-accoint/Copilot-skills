#!/usr/bin/env python3
"""Find overlaps in an ONTOLOGY.md: places where two entries share a meaning or an effect.

Usage: python3 overlap.py [path/to/ONTOLOGY.md]
Read-only. Prints one finding per line as "SEVERITY kind: message", then "  fix: ..." under it.
Exit code 0 means no warnings (notes may still print), 1 means warnings to review,
2 means the file couldn't be read or held no Object or Action Types.
A clean run narrows the review; it doesn't prove the design is good.
"""

import re
import sys
from itertools import combinations

# Every kind of finding: its severity and the fix to offer. Changing a rule's
# severity or advice means changing its line here and nothing else.
KINDS = {
    "duplicate-entry": ("warn", "Merge the two entries, or rename one and add the old name to its Avoid list."),
    "unknown-object": ("warn", "Set 'Acts on' to exactly one Object Type name from this file."),
    "name-collision": ("warn", "Rename the entry, or remove the word from the other entry's Avoid list."),
    "avoid-collision": ("warn", "Keep the word on one Avoid list, or qualify each use, e.g. 'bug (when it means a crash)'."),
    "shared-effect": ("warn", "Merge the two Action Types, or narrow one so their Effects don't meet."),
    "composite": ("warn", "Drop it and chain the parts, or keep it with an 'Accepted overlap:' bullet."),
    "derived-property": ("warn", "Drop the copy and filter on the original Property."),
    "property-is-link": ("warn", "Replace the Property with a Link Type between the two Object Types."),
    "foreign-effect": ("warn", "Move the change to an Action Type on that Object, or change 'Acts on'."),
    "multi-effect": ("note", "Fine if the changes always go together; otherwise split the Action Type."),
    "unparsed-effect": ("note", "Name Properties in backticks and Links as '<name> link' so the change can be checked."),
    "unknown-section": ("note", "Use the section names Object Types, Link Types, Action Types and Flagged ambiguities."),
}
SECTIONS = {"object types", "link types", "action types", "flagged ambiguities"}
ACCEPTED = re.compile(r"^\s*[-*]\s+\**accepted overlaps?:", re.IGNORECASE)
ADD_VERBS = r"adds?|creates?|attach(?:es)?|sets?"
REMOVE_VERBS = r"removes?|deletes?|drops?|clears?|unlinks?|detach(?:es)?"
FIELD = re.compile(r"^[-*]\s+\**([A-Za-z ]+?)\**:\**\s*(.*)$")
PROPERTY = re.compile(r"`(\w+)`\s*(?:\(([^)]*)\))?")

CHECKS = []


def check(fn):
    """Register a check. Each takes the parsed ontology and yields (kind, entries, message)."""
    CHECKS.append(fn)
    return fn


def has(term, text):
    """Whole-word, case-insensitive match that also works for terms like 'C++'."""
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.IGNORECASE) is not None


# ---------- parsing: the only code that knows the Markdown layout ----------

def strip_parens(text):
    while True:
        stripped = re.sub(r"\([^()]*\)", "", text)
        if stripped == text:
            return text
        text = stripped


def avoid_list(value):
    """'bug (when it means any Issue), PR' -> [('bug', 'bug (when it means any issue)'), ('pr', 'pr')]"""
    items, depth, cur = [], 0, ""
    for ch in value:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return [(strip_parens(i).strip().lower(), i.strip().lower()) for i in items if strip_parens(i).strip()]


def resolve_object(text, objects):
    """'Issues', 'issue (open ones)' -> 'Issue'; None if it names no Object Type."""
    text = re.sub(r"^(an?|the|each|every|one)\s+", "", strip_parens(text).strip().lower())
    for name in objects:
        if text in (name.lower(), name.lower() + "s"):
            return name
    return None


def parse(text):
    """Return a dict with entries (in order), objects, actions, links and accepted lines."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    onto = {"entries": [], "objects": {}, "actions": {}, "links": [], "accepted": [], "sections": []}
    section, entry = "", None
    for line in text.splitlines():
        line = line.rstrip()
        if line.startswith("## "):
            section, entry = line[3:].strip().lower(), None
            onto["sections"].append(line[3:].strip())
        elif line.startswith("### ") and section in ("object types", "action types"):
            entry = {"name": line[4:].strip(), "kind": section[:-6], "fields": {}}
            onto["entries"].append(entry)
            onto["objects" if section == "object types" else "actions"].setdefault(entry["name"], entry)
        elif section == "link types" and line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 3 and cells[0].lower() != "link" and not set(cells[0]) <= set("-: "):
                onto["links"].append({"name": cells[0], "from": cells[1], "to": cells[2]})
        elif section == "flagged ambiguities" and ACCEPTED.match(line):
            onto["accepted"].append(line)
        elif entry is not None and FIELD.match(line):
            m = FIELD.match(line)
            entry["fields"][m[1].strip().lower()] = m[2].strip()

    for obj in onto["objects"].values():
        obj["properties"] = {
            p: [v.strip().lower() for v in (kind or "").split("|")]
            for p, kind in PROPERTY.findall(obj["fields"].get("properties", ""))
        }
        obj["avoid"] = avoid_list(obj["fields"].get("avoid", ""))
    for act in onto["actions"].values():
        act["acts_on_text"] = act["fields"].get("acts on", "")
        act["acts_on"] = resolve_object(act["acts_on_text"], onto["objects"])
        act["effects"] = act["fields"].get("effects", "")
        act["avoid"] = avoid_list(act["fields"].get("avoid", ""))
    return onto


# ---------- reading Effects: turns an Effects sentence into the changes it makes ----------

def direction(before):
    """'add' or 'remove', from the last add or remove verb before a Link in its clause."""
    verbs = re.findall(rf"\b({ADD_VERBS}|{REMOVE_VERBS})\b", before, re.IGNORECASE)
    return "remove" if verbs and re.fullmatch(REMOVE_VERBS, verbs[-1], re.IGNORECASE) else "add"


def footprint(act, onto):
    """What an Action Type's Effects change: keys like 'Issue.state=closed', 'link tagged-with', 'Issue (create)'.
    Also returns Properties of other Object Types it changes."""
    effects, home = act["effects"], act["acts_on"]
    if home is None:
        return set(), []  # reported once as unknown-object
    own = onto["objects"][home]["properties"]
    links = {l["name"].lower() for l in onto["links"]}
    keys, foreign = set(), []
    for clause in re.split(r"[;.]", effects):
        for m in re.finditer(r"`([^`]+)`(?:\s*(?:to|=)\s*`?([\w-]+)`?(\s+or\b)?)?", clause):
            token, value, either = m[1], m[2], m[3]
            before = clause[: m.start()]
            owner = next((o for o in onto["objects"]
                          if o != home and re.search(rf"{re.escape(o)}[\u2019']s\s*$", before, re.IGNORECASE)), None)
            if token.lower() in links:
                keys.add(f"link {token} ({direction(before)})")
            elif token in own and not owner:
                keys.add(f"{home}.{token}" + (f"={value.lower()}" if value and not either else ""))
            else:
                owners = [owner] if owner else [o for o, obj in onto["objects"].items() if token in obj["properties"]]
                if owners and owners != [home]:
                    foreign.append((token, owners))
        for link in onto["links"]:
            for m in re.finditer(rf"(?<!\w){re.escape(link['name'])}\s+links?\b", clause, re.IGNORECASE):
                keys.add(f"link {link['name']} ({direction(clause[: m.start()])})")
    if re.search(r"\bcreates?\b(?![^;.]*\blinks?\b)", effects, re.IGNORECASE):
        keys.add(f"{home} (create)")
    if re.search(rf"\b(deletes?|removes?)\s+(the\s+|an?\s+|this\s+)?{re.escape(home)}\b", effects, re.IGNORECASE):
        keys.add(f"{home} (delete)")
    return keys, foreign


# ---------- checks: each reads the parsed ontology only ----------

@check
def duplicates(onto):
    seen = {}
    for e in onto["entries"]:
        key = e["name"].lower()
        if key in seen:
            yield "duplicate-entry", {e["name"]}, f"'{e['name']}' is defined more than once"
        else:
            seen[key] = True


@check
def sections(onto):
    for s in onto["sections"]:
        if s.lower() not in SECTIONS:
            yield "unknown-section", set(), f"section '{s}' is not read by this checker"


@check
def names(onto):
    """Within one kind (objects or actions), an avoided word must point one way only."""
    for group, label in ((onto["objects"], "Object Type"), (onto["actions"], "Action Type")):
        for a, b in combinations(group.values(), 2):
            for x, y in ((a, b), (b, a)):
                for term, _ in x["avoid"]:
                    if has(term, y["name"]):
                        yield ("name-collision", {x["name"], y["name"]},
                               f"{label} '{y['name']}' uses '{term}', which '{x['name']}' says to avoid")
            for full in sorted({f for _, f in a["avoid"]} & {f for _, f in b["avoid"]}):
                yield ("avoid-collision", {a["name"], b["name"]},
                       f"'{full}' is avoided by both '{a['name']}' and '{b['name']}', so it can't map to one entry")


@check
def properties(onto):
    objects, links = onto["objects"], onto["links"]
    targets = {o.lower().replace(" ", "_"): f"Object Type '{o}'" for o in objects}
    targets.update({l["name"].lower().replace("-", "_"): f"Link Type '{l['name']}'" for l in links})
    for obj in objects.values():
        for p, values in obj["properties"].items():
            base = re.sub(r"^(is|has)_", "", p)
            if values == ["boolean"]:
                for q, q_values in obj["properties"].items():
                    if q != p and base in q_values:
                        yield "derived-property", {obj["name"]}, f"{obj['name']}.{p} restates {obj['name']}.{q} = {base}"
            named = [f"Object Type '{o}'" for o in objects if o != obj["name"] and any(has(o, v) for v in values)]
            target = targets.get(base) or targets.get(base.rstrip("s")) or (named[0] if named else None)
            if target and target != f"Object Type '{obj['name']}'":
                yield "property-is-link", {obj["name"]}, f"{obj['name']}.{p} points at {target}"


@check
def action_targets(onto):
    for act in onto["actions"].values():
        if act["acts_on"] is None:
            said = act["acts_on_text"] or "nothing"
            yield "unknown-object", {act["name"]}, f"'{act['name']}' acts on {said!r}, which is not an Object Type here"


@check
def effects(onto):
    prints = {}
    for act in onto["actions"].values():
        keys, foreign = footprint(act, onto)
        prints[act["name"]] = keys
        for token, owners in foreign:
            yield ("foreign-effect", {act["name"]},
                   f"'{act['name']}' acts on {act['acts_on'] or '?'} but changes {'/'.join(owners)}.{token}")
        if not keys and not foreign and act["effects"]:
            yield "unparsed-effect", {act["name"]}, f"'{act['name']}': can't tell what its Effects change"

    parts_of = {}
    for name, keys in prints.items():
        parts, seen = [], set()
        for other, k in prints.items():  # one Action Type per distinct change, first in file order
            if other != name and k and k <= keys and k != keys and frozenset(k) not in seen:
                parts.append(other)
                seen.add(frozenset(k))
        if len(keys) >= 2 and len(parts) >= 2 and set().union(*(prints[p] for p in parts)) == keys:
            parts_of[name] = parts
            yield "composite", {name, *parts}, f"'{name}' only repeats {' + '.join(sorted(parts))}"
        elif len(keys) >= 2:
            yield "multi-effect", {name}, f"'{name}' changes {len(keys)} things: {', '.join(sorted(keys))}"

    for a, b in combinations(prints, 2):
        if b in parts_of.get(a, []) or a in parts_of.get(b, []):
            continue  # already reported once as a composite
        for key in sorted(k for k in prints[a] if any(same_change(k, j) for j in prints[b])):
            yield "shared-effect", {a, b}, f"'{a}' and '{b}' both change {key}"


def same_change(a, b):
    """'Issue.priority' (any value) is the same change as 'Issue.priority=high'."""
    return a == b or a.split("=")[0] == b or b.split("=")[0] == a


# ---------- running ----------

def named_in(line, names):
    """Entry names in a line, longest first, so 'Label Issue' doesn't also count as 'Label' and 'Issue'."""
    found = set()
    for name in sorted(names, key=len, reverse=True):
        if has(name, line):
            found.add(name)
            line = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", line, flags=re.IGNORECASE)
    return found


def audit(text):
    """Return (findings, number accepted, parsed ontology). An overlap between two or more entries
    is silenced by an 'Accepted overlap:' bullet that names all of them; single-entry findings never are."""
    onto = parse(text)
    found = [f for fn in CHECKS for f in fn(onto)]
    names = list(onto["objects"]) + list(onto["actions"])
    accepted = [named_in(line, names) for line in onto["accepted"]]
    kept = [f for f in found if not (len(f[1]) >= 2 and any(f[1] <= ok for ok in accepted))]
    return kept, len(found) - len(kept), onto


def main(argv):
    if len(argv) > 1 or argv[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 2
    path = argv[0] if argv else "ONTOLOGY.md"
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as err:
        print(f"Can't read {path}: {err}")
        return 2
    found, accepted, onto = audit(text)
    if not onto["objects"] and not onto["actions"]:
        print(f"No Object Types or Action Types found in {path}. Is it an ONTOLOGY.md with '## Object Types' "
              "and '### <Name>' entries?")
        return 2
    order = {"warn": 0, "note": 1}
    for kind, _, message in sorted(found, key=lambda f: (order[KINDS[f[0]][0]], f[0], f[2])):
        severity, fix = KINDS[kind]
        print(f"{severity.upper():<5} {kind}: {message}\n      fix: {fix}")
    warnings = sum(KINDS[k][0] == "warn" for k, _, _ in found)
    print(f"Checked {len(onto['objects'])} Object Type(s), {len(onto['links'])} Link Type(s), "
          f"{len(onto['actions'])} Action Type(s): {warnings} warning(s), {len(found) - warnings} note(s), "
          f"{accepted} accepted.")
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

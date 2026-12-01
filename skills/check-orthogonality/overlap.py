#!/usr/bin/env python3
"""Find overlaps in an ONTOLOGY.md: places where two entries share a meaning or an effect.

Usage: python3 overlap.py [path/to/ONTOLOGY.md]
Read-only. Prints one finding per line as SEVERITY kind: message.
Exit code 0 means no warnings (notes may still print), 1 means warnings to review,
2 means a usage error. A clean run narrows the review; it doesn't prove the design is good.

A bullet under "Flagged ambiguities" that contains "Accepted overlap:" and names
entries silences findings that involve only those entries.
"""

import re
import sys
from itertools import combinations

# Every check and its severity lives here, so changing a rule means changing one line.
SEVERITY = {
    "shared-effect": "warn",  # two Action Types change the same Property or Link
    "composite": "warn",  # an Action Type only repeats two or more others
    "name-collision": "warn",  # an entry is named with a word another entry says to avoid
    "avoid-collision": "warn",  # one avoided word points at two entries, so it can't be mapped
    "derived-property": "warn",  # a Property restates a value of another Property
    "property-is-link": "warn",  # a Property names another Object Type or a Link Type
    "foreign-effect": "warn",  # an Action Type changes a Property of an Object it doesn't act on
    "multi-effect": "note",  # an Action Type changes more than one thing
    "unparsed-effect": "note",  # the Effects line names nothing this script recognizes
}
ACCEPT_MARK = "accepted overlap:"
LIFECYCLE = re.compile(r"\b(creates?|deletes?|removes? the)\b", re.IGNORECASE)
BACKTICK = re.compile(r"`([^`]+)`")
PROPERTY = re.compile(r"`(\w+)`\s*(?:\(([^)]*)\))?")


# ---------- parsing ----------

def avoid_terms(value):
    """'bug (when it means any Issue), PR (fine, but...)' -> ['bug', 'pr']"""
    value = re.sub(r"\([^)]*\)", "", value)
    return [t.strip().lower() for t in value.split(",") if t.strip()]


def parse(text):
    """Return objects, links, actions and accepted-overlap sets from ontology Markdown."""
    objects, actions, links, accepted = {}, {}, [], []
    section, entry = "", None
    for line in text.splitlines():
        if line.startswith("## "):
            section, entry = line[3:].strip().lower(), None
            continue
        if line.startswith("### "):
            name = line[4:].strip()
            entry = {"name": name, "fields": {}}
            if section == "object types":
                objects[name] = entry
            elif section == "action types":
                actions[name] = entry
            continue
        if section == "link types" and line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 3 and cells[0].lower() != "link" and not set(cells[0]) <= set("-: "):
                links.append({"name": cells[0], "from": cells[1], "to": cells[2]})
            continue
        if section == "flagged ambiguities" and ACCEPT_MARK in line.lower():
            accepted.append(line)
            continue
        m = re.match(r"^-\s*([A-Za-z ]+):\s*(.*)$", line)
        if entry is not None and m:
            entry["fields"][m[1].strip().lower()] = m[2].strip()

    for obj in objects.values():
        obj["properties"] = {
            p: [v.strip().lower() for v in (kind or "").split("|")]
            for p, kind in PROPERTY.findall(obj["fields"].get("properties", ""))
        }
        obj["avoid"] = avoid_terms(obj["fields"].get("avoid", ""))
    for act in actions.values():
        act["acts_on"] = act["fields"].get("acts on", "").strip()
        act["avoid"] = avoid_terms(act["fields"].get("avoid", ""))

    names = sorted(list(objects) + list(actions), key=len, reverse=True)
    return objects, links, actions, [named_in(line, names) for line in accepted]


def named_in(line, names):
    """Entry names in a line, longest first, so 'Label Issue' doesn't also count as 'Label' and 'Issue'."""
    found = set()
    for name in names:
        pattern = re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)
        if pattern.search(line):
            found.add(name)
            line = pattern.sub(" ", line)
    return found


def footprint(act, objects, links):
    """What an Action Type's Effects change: a set of keys, plus any foreign Properties."""
    effects = act["fields"].get("effects", "")
    own = objects.get(act["acts_on"], {}).get("properties", {})
    keys, foreign = set(), []
    for token in BACKTICK.findall(effects):
        if token in own:
            keys.add(f"{act['acts_on']}.{token}")
        else:
            owners = [o for o, obj in objects.items() if token in obj["properties"]]
            if owners:
                foreign.append((token, owners))
    for link in links:
        if re.search(rf"\b{re.escape(link['name'])}\b", effects, re.IGNORECASE):
            keys.add(f"link {link['name']}")
    if LIFECYCLE.search(effects):
        keys.add(f"{act['acts_on']} (create/delete)")
    return keys, foreign


# ---------- checks ----------

def word_in(term, name):
    return re.search(rf"\b{re.escape(term)}\b", name.lower()) is not None


def check_names(group, kind_label):
    """Within one kind of entry (objects or actions), avoided words must point one way only."""
    found = []
    for a, b in combinations(group.values(), 2):
        for x, y in ((a, b), (b, a)):
            for term in x["avoid"]:
                if word_in(term, y["name"]):
                    found.append(("name-collision", {x["name"], y["name"]},
                                  f"{kind_label} '{y['name']}' uses '{term}', which '{x['name']}' says to avoid"))
        for term in sorted(set(a["avoid"]) & set(b["avoid"])):
            found.append(("avoid-collision", {a["name"], b["name"]},
                          f"'{term}' is avoided by both '{a['name']}' and '{b['name']}', so it can't map to one entry"))
    return found


def check_properties(objects, links):
    found = []
    object_keys = {o.lower().replace(" ", "_"): o for o in objects}
    link_keys = {l["name"].lower().replace("-", "_"): l["name"] for l in links}
    for obj in objects.values():
        props = obj["properties"]
        for p, values in props.items():
            base = re.sub(r"^(is|has)_", "", p)
            if values == ["boolean"]:
                for q, q_values in props.items():
                    if q != p and base in q_values:
                        found.append(("derived-property", {obj["name"]},
                                      f"{obj['name']}.{p} restates {obj['name']}.{q} = {base}"))
            target = object_keys.get(base) or link_keys.get(base)
            if target and target != obj["name"]:
                found.append(("property-is-link", {obj["name"], target},
                              f"{obj['name']}.{p} points at '{target}'; model it as a Link Type"))
    return found


def check_actions(actions, objects, links):
    found = []
    prints = {}
    for act in actions.values():
        keys, foreign = footprint(act, objects, links)
        prints[act["name"]] = keys
        for token, owners in foreign:
            found.append(("foreign-effect", {act["name"], *owners},
                          f"'{act['name']}' acts on {act['acts_on'] or '?'} but changes {'/'.join(owners)}.{token}"))
        if not keys and act["fields"].get("effects"):
            found.append(("unparsed-effect", {act["name"]},
                          f"'{act['name']}': can't tell what its Effects change; name Properties in backticks or Links by name"))

    composite_parts = {}
    for name, keys in prints.items():
        parts = [o for o, k in prints.items() if o != name and k and k <= keys]
        if len(keys) >= 2 and len(parts) >= 2 and set().union(*(prints[p] for p in parts)) == keys:
            composite_parts[name] = parts
            found.append(("composite", {name, *parts},
                          f"'{name}' only repeats {' + '.join(sorted(parts))}"))
        elif len(keys) >= 2:
            found.append(("multi-effect", {name},
                          f"'{name}' changes {len(keys)} things: {', '.join(sorted(keys))}"))

    for a, b in combinations(prints, 2):
        if b in composite_parts.get(a, []) or a in composite_parts.get(b, []):
            continue  # already reported once as a composite
        for key in sorted(prints[a] & prints[b]):
            found.append(("shared-effect", {a, b}, f"'{a}' and '{b}' both change {key}"))
    return found


def audit(text):
    objects, links, actions, accepted = parse(text)
    found = (
        check_names(objects, "Object Type")
        + check_names(actions, "Action Type")
        + check_properties(objects, links)
        + check_actions(actions, objects, links)
    )
    kept = [f for f in found if not any(f[1] <= ok for ok in accepted)]
    return kept, len(found) - len(kept), (len(objects), len(links), len(actions))


def main(argv):
    path = argv[0] if argv else "ONTOLOGY.md"
    if len(argv) > 1:
        print(__doc__.strip())
        return 2
    try:
        text = open(path, encoding="utf-8").read()
    except (FileNotFoundError, IsADirectoryError):
        print(f"No ontology file at {path}.")
        return 2
    found, silenced, (n_obj, n_link, n_act) = audit(text)
    order = {"warn": 0, "note": 1}
    for kind, _, message in sorted(found, key=lambda f: (order[SEVERITY[f[0]]], f[0], f[2])):
        print(f"{SEVERITY[kind].upper():<5} {kind}: {message}")
    warnings = sum(SEVERITY[k] == "warn" for k, _, _ in found)
    print(f"Checked {n_obj} Object Type(s), {n_link} Link Type(s), {n_act} Action Type(s): "
          f"{warnings} warning(s), {len(found) - warnings} note(s), {silenced} accepted.")
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

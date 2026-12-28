# Accepted overlaps silence exactly what they name

## Object Types

### Issue
- Properties: `state` (open | closed), `closed` (boolean)

### Person
- Properties: `login` (string)

## Link Types

| Link | From | To | Cardinality |
| --- | --- | --- | --- |
| tagged-with | Issue | Label | many-to-many |
| assigned-to | Issue | Person | many-to-many |

## Action Types

### Label Issue
- Acts on: Issue
- Effects: adds a tagged-with link

### Assign Issue
- Acts on: Issue
- Effects: adds an assigned-to link

### Tag Issue
- Acts on: Issue
- Effects: adds a tagged-with link

### Triage Issue
- Acts on: Issue
- Effects: adds a tagged-with link and an assigned-to link

## Flagged ambiguities

  * **Accepted overlaps:** Triage Issue is a shortcut for Label Issue then Assign Issue, for any Issue.
- Accepted overlap: Tag Issue is fine. (Names only one of the two entries in its overlap, so this silences nothing.)
- Accepted overlap: Issue keeps `closed` for old reports. (One entry is not an overlap, so this silences nothing.)

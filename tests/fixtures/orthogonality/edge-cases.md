# Legitimate patterns that must stay clean

<!-- A commented-out example must be ignored:
### Issue
- Avoid: ticket
- Accepted overlap: Issue
-->

## Object Types

### Issue
- Properties: `state` (open | closed), `updated_at` (date)
- **Avoid:** ticket, bug (when it means any Issue), C++ (the language (not a ticket))

### Report
- Properties: `state` (draft | final)
- **Avoid:** bug (when it means a crash report)

### Label
- Properties: `color` (hex)

## Link Types

| Link | From | To | Cardinality |
| --- | --- | --- | --- |
| tagged-with | Issue | Label | many-to-many |
| reads | Report | Issue | many-to-many |

## Action Types

### Open Issue
- Acts on: Issues
- Effects: creates an Issue

### Delete Issue
- Acts on: Issue (any state)
- Effects: deletes the Issue

### Close Issue
- Acts on: Issue
- Effects: sets `state` to closed

### Reopen Issue
- Acts on: Issue
- Effects: sets `state` to open; the reviewer reads the Issue again

### Untag Issue
- Acts on: Issue
- Effects: removes the tagged-with link to a Label

### Tag Issue
- Acts on: Issue
- Effects: adds a tagged-with link to a Label

### Finalize Report
- Acts on: Report
- Effects: sets `state` to final

## Flagged ambiguities

- Not an accepted overlap: Close Issue and Reopen Issue change `state` to different values, which is fine.

# How Effects wording is read: link direction, values, whose Property, odd names

## Object Types

### Issue
- Properties: `state` (open | closed), `priority` (low | high), `persons` (string)

### Person
- Properties: `state` (active | gone)

### C++ Library
- Properties: `version` (string)

### Package
- Properties: `version` (string)
- Avoid: c++

## Link Types

| Link | From | To | Cardinality |
| --- | --- | --- | --- |
| tagged-with | Issue | Label | many-to-many |
| assigned-to | Issue | Person | many-to-many |

## Action Types

### Label Issue
- Acts on: an Issue
- Effects: adds a tagged-with link

### Unlabel Issue
- Acts on: Issue
- Effects: unlinks every tagged-with link

### Relabel Issue
- Acts on: Issue
- Effects: removes the old tagged-with link and adds a new tagged-with link

### Clear Labels
- Acts on: Issue
- Effects: clears the tagged-with links; drops nothing else

### Assign Issue
- Acts on: Issue
- Effects: attaches an assigned-to link

### Unassign Issue
- Acts on: Issue
- Effects: deletes the assigned-to link

### Prioritize Issue
- Acts on: Issue
- Effects: changes `priority`

### Escalate Issue
- Acts on: Issue
- Effects: sets `priority` to high

### Bump Issue
- Acts on: Issue
- Effects: sets `priority` to high; adds an assigned-to link

### Boost Issue
- Acts on: Issue
- Effects: sets `priority` to high; adds an assigned-to link

### Toggle Issue
- Acts on: Issue
- Effects: sets `state` to open or closed

### Retire Assignee
- Acts on: Issue
- Effects: sets the Person’s `state` to gone

### Release Library
- Acts on: C++ Library
- Effects: sets `version`

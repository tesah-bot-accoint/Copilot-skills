# One of every finding

## Object Types

### Issue
- Properties: `state` (open | closed), `closed` (boolean), `labels` (string), `owner` (a Person)
- Avoid: ticket, tag

### Person
- Properties: `login` (string)
- Avoid: user, tag

### Issue
- Properties: `title` (string)

## Link Types

| Link | From | To | Cardinality |
| --- | --- | --- | --- |
| labels | Issue | Person | many-to-many |
| assigned-to | Issue | Person | many-to-many |

## Action Types

### Close Issue
- Acts on: Issue
- Effects: sets `state` to closed
- Avoid: archive

### Archive Issue
- Acts on: Issue
- Effects: sets `state` to closed

### Assign Issue
- Acts on: Issue
- Effects: adds an assigned-to link

### Label Issue
- Acts on: Issue
- Effects: adds a labels link

### Triage Issue
- Acts on: Issue
- Effects: adds a labels link and an assigned-to link

### Rename Person
- Acts on: Issue
- Effects: sets `login`

### Escalate Issue
- Acts on: Issue
- Effects: sets `state` to open; adds an assigned-to link; notifies the team

### Ping Issue
- Acts on: Issue
- Effects: sends a reminder

### Merge Ticket
- Acts on: Tickets
- Effects: sends a reminder

## Glossary

- An unknown section.

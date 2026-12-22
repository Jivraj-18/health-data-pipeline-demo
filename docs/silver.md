# Silver

Silver turns the raw copies in bronze into data we can trust. It does three
things: cleans the rows, matches patients to members, and links claims to
visits.

```mermaid
flowchart LR
  B["Bronze<br/>raw copies"] --> C["Clean rows"]
  B --> R["Rejected rows<br/>with the reason"]
  C --> M["Match people"]
  M --> L["Link claims<br/>to visits"]
```

## Cleaning

Silver keeps the newest version of every row. Bad rows are set aside with the
reason, never deleted, so that someone can fix them at the source.

| Problem | Rows set aside |
|---|---|
| The same claim entered twice | 5 |
| A claim with no member | 3 |
| A claim for a member who doesn't exist | 3 |
| A claim with a negative amount | 2 |
| A visit that ends before it begins | 2 |

Every raw row must end up clean, rejected, or replaced by a newer version of
itself. The build checks this for each table every time it runs. It runs by itself
whenever new rows arrive.

## Matching people

| Round | What agrees | What happens | People |
|---|---|---|---|
| 1 | Name, birth date and ZIP code | Matched automatically | 910 |
| 2 | Everything except the first name | A person decides | 40 |
| 3 | Everything except the ZIP code | A person decides | 30 |

If someone could match more than one person, the computer never picks. It lists
the choices and asks.

## The review step

The computer suggests, and a person decides. The review app shows both records
side by side and highlights what differs, such as Katherine and Kathy. The
reviewer clicks **Approve** or **Reject**.

- Until someone approves a suggestion, it isn't used.
- Rejected suggestions aren't offered again.
- Decisions are stored separately, so rebuilding silver never loses them.

Approving all 70 suggestions links 148 more claims to their visits.

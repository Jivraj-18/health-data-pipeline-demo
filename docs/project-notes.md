# Project notes

## Decisions

- **Review decisions are kept outside silver.** Silver is rebuilt often. People's
  approvals and rejections are stored separately, so a rebuild can't erase them.
- **The computer matches only when everything agrees.** Anything less, or more
  than one possible match, goes to a person.
- **Bad rows are set aside, not deleted.** Each one is kept with its reason.

## Assumptions

- **People waiting for review aren't linked.** Their claims stay unlinked until
  someone approves the match, so totals can be too low until then.
- **Some claims will never link.** Members also use hospitals that Orvendale
  doesn't own. Those claims are counted separately, not treated as errors.
- **Deleted records aren't noticed.** If a row is deleted at the source, silver
  keeps its last version.

## Open questions

- In a real organization, who reviews the matches, and how quickly?

## Costs

- **The review app uses Snowflake computing time while it's open.** Close it after
  each demo.
- **Keep the warehouse's auto-suspend short.** It is set to 60 seconds, so
  computing stops soon after the work does.

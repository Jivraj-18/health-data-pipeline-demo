# Assumptions and limits

## Data

| Assumption or limit | Impact |
|---|---|
| Source rows are added or updated, never deleted. | A row deleted at the source stays in silver at its last version. |
| Every update also changes `updated_at`. | Once we copy only changes, an update that doesn't is missed. |
| All times are in UTC. | Local times would need converting first. |

## Matching

| Assumption or limit | Impact |
|---|---|
| Matching handles only the differences we planned for: nicknames and people who moved. | A mistyped birth date or a changed last name would be missed. |
| The demo's result of 0 wrong and 0 missed is on made-up data. | It isn't a real-world accuracy figure. |
| People with pending suggestions aren't linked to claims. | Totals are too low until someone approves them. The dashboard says how many stays may be added. |
| Members also use hospitals that Orvendale doesn't own. | Those claims never link to a visit. They are counted separately, not as errors. |

## Services

| Assumption or limit | Impact |
|---|---|
| The demo databases use Azure's free tier. | They go offline if the monthly free limit is reached. Check usage before demo day. |
| The databases go to sleep when idle. | The first connection can fail or take a minute. Wake them before a demo. |
| Azure Data Factory is supported, but [Microsoft's new features](https://learn.microsoft.com/en-us/fabric/data-factory/compare-fabric-data-factory-and-azure-data-factory) go to Fabric Data Factory. | It works today. A long-term project should consider Fabric. |

## Reporting

| Assumption or limit | Impact |
|---|---|
| The data covers September 23 to December 21, 2026. | September and December are partial months, so don't compare them with full ones. |
| Recent claims are often still awaiting a payment decision. | The latest weeks look cheaper than they will turn out to be. |

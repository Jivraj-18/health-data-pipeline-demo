# Assumptions and limits

## Data

| Assumption or limit | Impact |
|---|---|
| Source rows are added or updated, never deleted. | A row deleted at the source stays in silver at its last version. |
| Every update also changes `updated_at`. | A row changed without it is missed. |
| Rows are saved within 2 minutes of their `updated_at` time. | A row saved later than that could be missed. |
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
| The demo runs across regions: Azure Central India to Snowflake East US 2. | The trial Azure subscription doesn't allow SQL servers in East US 2, where our Snowflake account is. A real deployment keeps everything in one region. |
| Changes take about 5 minutes to reach the dashboard. In a 15-minute test, most took under 5 minutes and the slowest took 7. | Most of that is waiting for the 5-minute window to end. Seconds would need a streaming tool. |
| The demo databases use Azure's free tier. | They go offline if the monthly free limit is reached. Check usage before demo day. |
| The free databases go to sleep after about 15 idle minutes. | The first connection can fail or take a minute. The demo panel wakes them before it copies. |
| Azure Data Factory is supported, but [Microsoft's new features](https://learn.microsoft.com/en-us/fabric/data-factory/compare-fabric-data-factory-and-azure-data-factory) go to Fabric Data Factory. | It works today. A long-term project should consider Fabric. |

| Preparing a demo deletes the demo database and pipeline. | Never use it on a system that people rely on. |
| The demo panel works on one computer, for one presenter at a time. | Two people pressing buttons at once would confuse it. |
| The Snowflake access token expires after a while. | The panel can't load or clean data until it's replaced. It shows the days left. |
| "Rebuild everything from code" has not been tried yet. | Test it well before relying on it. |

## Reporting

| Assumption or limit | Impact |
|---|---|
| The data covers September 23 to December 21, 2026. | September and December are partial months, so don't compare them with full ones. |
| Recent claims are often still awaiting a payment decision. | The latest weeks look cheaper than they will turn out to be. |

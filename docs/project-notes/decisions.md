# Decisions

## Moving the data

| Decision | Why | Alternatives considered |
|---|---|---|
| Azure Data Factory and Blob Storage | Each step is visible, and the files are a record we can reload from without touching the source systems. | Snowflake Openflow. It isn't available on a trial without adding payment details or Snowflake's approval. A production project should evaluate it. |
| Parquet files, one new file per run, never overwritten | Compact, keeps data types, and older copies stay available. | CSV files, or replacing the same file each time |
| Find new and updated rows by their `updated_at` time | Copies only what changed. | SQL Server Change Tracking or change data capture (CDC) |
| Copy changes in fixed 5-minute windows (a "tumbling window" trigger) | Azure remembers which windows are done and retries failed ones. 5 minutes is the shortest it allows. | Keep our own table of the last time copied, which we would have to maintain |
| Overlap the windows by 2 minutes | Rows saved a moment late aren't missed. Silver removes the repeats. | No overlap |
| Start the trigger fresh each time, with one catch-up copy | A stopped trigger replays every window it missed, which could mean hundreds of runs. | Restart the old trigger |
| Snowflake loads files when Azure says they have arrived (Snowpipe) | Nothing runs, or costs, while no files arrive. | Check for files on a timer |
| Rebuild silver with a task that starts when new rows arrive | It reuses the tested build, keeps the checks in one place, and runs only when needed. | Dynamic tables, which refresh by themselves but would mean rewriting the build |
| Deletes are out of scope for now | An `updated_at` time can't show that a row was deleted. | Change Tracking or CDC, which record deletes |
| The demo runs across regions: Azure Central India to Snowflake East US 2 | The trial Azure subscription doesn't allow SQL servers in East US 2, where our Snowflake account is. A real deployment keeps everything in one region. | West US 3, which was available but is still a different region |

## Showing the demo

| Decision | Why | Alternatives considered |
|---|---|---|
| A control panel on the presenter's own computer | It uses their existing sign-in, and no password leaves the computer. | A website, which would need its own sign-in and stored passwords |
| In step mode, Snowflake's automatic loaders are paused, not replaced | The same loaders do all the loading, so no file is ever loaded twice. | A separate load command, which doesn't share the loaders' memory |
| Every demo starts with nothing after the source systems | The audience sees the pipeline, tables and answers being built. | Keep the empty tables and pipeline, which is faster but less convincing |
| The empty Data Factory and storage container are kept | Their permissions can take up to 30 minutes to work again. | Delete them too |
| The two apps have their own database | They survive when the demo database is deleted. | Deploy them again in every demo |
| Every demo starts from the original data | The numbers are the same every time. | Let live changes build up |
| Live mode stops by itself after 30 minutes, enforced in Azure | It works even if the presenter's computer is off. | Rely on someone remembering |
| A rebuild keeps the storage account and empties it | Azure can hold a deleted account's name for weeks, and a new name needs new approvals. | Delete and recreate it |

## Security

| Decision | Why | Alternatives considered |
|---|---|---|
| No passwords between systems: Microsoft sign-in and managed identities | There is no password or key to leak or replace. | Database passwords, storage keys |
| Data Factory definitions are kept in this project with placeholders | Server names stay private. | Data Factory's built-in Git link, which would publish them |

One exception: the scripts that run Snowflake SQL sign in with a personal
access token. It expires, and is never published.

## Data quality and matching

| Decision | Why | Alternatives considered |
|---|---|---|
| The made-up history uses a fixed seed and fixed dates | Every reset gives identical data. | Random data, or dates counted back from today |
| Live activity comes from a small program in Azure | It works without anyone's laptop, and can be switched on and off. | A script on a laptop |
| Half of new inpatient stays are recorded when the patient leaves | Otherwise no finished stay could appear during a short demo. | Record every stay on admission only |
| Silver keeps the latest version of each row, not the latest file | It still works when a file holds only the changes. | Use only the newest file |
| Bad rows are set aside with a reason, never deleted | They can be fixed at the source, and every raw row is accounted for: raw = clean + rejected. Older versions of a row are counted separately. | Delete them, or fix them silently |
| Only exact matches are automatic | A wrong match mixes up two people's records. | Accept near matches automatically |
| Near matches are suggestions that a person approves or rejects | People can judge what a rule can't. | Ignore them |
| Anyone with more than one possible match goes to a person | The computer would be guessing. | Pick the closest |
| Review decisions are stored outside silver | Silver is rebuilt often, and a rebuild must not lose people's work. | Store them in silver |

## Measuring cost

These definitions are written once, in gold, and used everywhere.

| Decision | Why | Alternatives considered |
|---|---|---|
| A "stay" means an inpatient stay | Emergency and outpatient visits are short and cheap. Mixing them in makes a stay look cheaper than it is. | Count every visit |
| Cost = the paid amount on paid claims. A denied claim counts as $0. | It is what the insurer really spent. | The billed amount |
| Average paid per stay = total paid / **paid** stays only | It answers "when we pay for a stay, how much is it?" | Include denied stays as $0, which lowers the average |
| Denial rate = denied / (paid + denied), shown next to the average | The average leaves denied stays out, so readers need to see how many there are. | Divide by all stays, including undecided ones |
| Stays awaiting a payment decision are shown separately | Their cost isn't known yet. | Count them as $0 |
| Stays awaiting person review are shown as "may be added" | Nobody has confirmed those matches. | Add them to the totals |
| Gold has no names, birth dates, ZIP codes, or patient and member codes | Business users don't need them. | Hide them in the dashboard only |
| Gold uses views | The data is small, and views are always up to date with silver. | Dynamic tables, worth considering if the data grows |

## Ways to transfer data without Blob

Almost every option stages the data somewhere on the way. The real difference
is **who manages that staging area**.

| Option | How it works | Who manages the staging | Main trade-off |
|---|---|---|---|
| **Data Factory and Blob** (our choice) | Copies tables to files, which Snowflake then loads. | We do | More parts to set up, but every step is visible and the files can be reloaded. |
| [Snowflake Openflow](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/sql-server/about) | Snowflake's own service. It reads changes from SQL Server and streams them in. | Snowflake. No files to look after. | Fewer parts, but tables need primary keys, change tracking must be turned on at the source, and it isn't included in a free trial. |
| Managed tools: [Fivetran](https://fivetran.com/docs/destinations/snowflake/troubleshooting/internal-vs-external-staging), [Qlik Replicate](https://help.qlik.com/en-US/replicate/November2025/Content/Replicate/Main/Snowflake-Target/Snowflake-target-prerequisites.htm), [Airbyte](https://docs.airbyte.com/integrations/destinations/snowflake), [Matillion](https://docs.matillion.com/metl/docs/2975446/) | A bought tool connects to both ends and runs the copies. | Mostly the tool. Fivetran uses its own storage. Airbyte uses Snowflake's. Qlik and Matillion can use Snowflake's or yours. | Quick to start, but there is a license to pay for and another company may handle the data. |
| [Python script](https://docs.snowflake.com/en/developer-guide/python-connector/python-connector-api) with Snowflake's connector | Our own code reads the tables and sends them to Snowflake. | The connector, using a temporary Snowflake stage | Cheap and flexible, but we would build and maintain the scheduling, retries and alerts. |
| [Snowpipe Streaming](https://docs.snowflake.com/en/user-guide/snowpipe-streaming/data-load-snowpipe-streaming-overview) | An application sends rows straight into Snowflake tables. | Nobody. There are no staging files. | Data arrives within seconds, but something still has to read the source and send the rows. |
| Kafka and [Debezium](https://debezium.io/documentation/reference/stable/connectors/sqlserver.html) | Debezium reads every change, including deletes. Kafka passes them to Snowflake. | We do. Kafka holds the changes. | Best for constant change and many receivers, but the most to run. CDC must be turned on at the source. |

**Why Data Factory and Blob?** For this demo, being able to see and explain each
step matters more than having the fewest parts. It runs on a trial account, costs
cents, and leaves a file for every copy.

*Tool details checked in December 2026. These products change often, so check
again before choosing one.*

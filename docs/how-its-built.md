# How it's built

This page explains each step of the build: what was done and why. New steps are
added as they are finished.

## 1. Set up the tools

| Tool | What it's for |
|---|---|
| Git | Keeps a history of every change to the project. |
| GitHub CLI (`gh`) | Creates and manages the GitHub repository from the command line. |
| Azure CLI (`az`) | Creates and manages resources in Azure. |
| go-sqlcmd (`sqlcmd`) | Runs SQL scripts against the databases. |
| MkDocs with the Material theme | Turns plain text pages into this website. |

## 2. Write down the table designs

Each source system has one `schema.sql` file that defines its tables. Keeping
the design in a file means that anyone can review it, and the same database can
be rebuilt at any time.

The [hospital](sources/hospital-system.md) and
[billing](sources/billing-system.md) data dictionaries show their SQL directly
from those files, so there is no second copy to keep up to date.

## 3. Keep private details out

This project is public, so names of servers, account details and secrets are
never included. Environment details are kept in a `local/` folder that Git is
told to ignore.

## 4. Publish this site

The project is stored on GitHub. Every time a change reaches the `main` branch,
GitHub rebuilds this site and publishes it with GitHub Pages. If the build
finds a problem such as a broken link, it stops, and the previous version stays
online.

## 5. Create the databases in Azure

| What was created | Why |
|---|---|
| Resource group | A folder that holds everything for the demo, so it can all be deleted with one command. |
| SQL server | The front door that both databases sit behind. It controls who can sign in and from where. |
| Two databases, `ehr_db` and `billing_db` | One for each source system, kept separate as they would be in a real organization. |

**Signing in.** The server accepts only Microsoft Entra sign-ins, which are
Microsoft accounts managed in Azure. Database passwords are turned off, so
there is no password to leak.

**Connecting.** A firewall blocks all connections except those from one
computer and from Azure services. Azure Data Factory will need the second rule
later. That rule covers all of Azure, not only this project, so signing in is
still what protects the data. A production setup would normally use a private
connection instead.

**Cost.** Both databases use Azure's free monthly allowance. They are
"serverless", which means that they go to sleep after 60 minutes without use
and wake up at the next connection. The first connection after a sleep can take
a minute or so.

## 6. Create the tables

Each `schema.sql` file was run against its own database. The databases were
then asked to list their tables and columns, to confirm that they match the
design.

All the tables start empty except `claim_status`, which holds its three status
labels: Pending, Paid and Denied.

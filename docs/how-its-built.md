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

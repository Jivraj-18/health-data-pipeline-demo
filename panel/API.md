# Demo panel API

The page (`index.html`, `admin.html` and their scripts) talks to the backend only
through the endpoints below. Anything that answers them the same way, such as a
Cloudflare Worker, can replace `server.py` without changing the page.

The backend runs at `http://localhost:8765` and answers only this computer.

## Rules

- Everything is JSON. Times are UTC, such as `2026-12-22T16:30:00Z`.
- Every `POST` needs the header `X-Demo-Panel: 1`. Requests from other websites
  are refused.
- Passwords, keys and tokens are never sent to the page.
- Only one job runs at a time. Starting one returns at once; follow it with
  `GET /api/state`.

## Reading

| Endpoint | Returns |
|---|---|
| `GET /api/state` | Everything the page shows. Answers from memory, so it's fast and costs nothing. |
| `GET /api/links` | Addresses in the Azure portal and Snowflake |
| `GET /api/code/{1-6}` | The code behind a stage, read from the project's files |
| `GET /api/rebuild` | The rebuild steps, and which are finished |

### `GET /api/state`

| Field | Meaning |
|---|---|
| `version` | Changes when the page's files do. An open page reloads itself. |
| `prepared_at` | When Prepare demo last finished, or `null` |
| `job` | The latest job, described below, or `null` |
| `refreshing` | `true` while the real systems are being read |
| `stages` | For each stage: `stage`, `status` (`waiting`, `running` or `done`) and `enabled` (whether its button works). |
| `progress` | `prepared`, `pipeline` (built or not), `copying`, `copied`, `loaded`, `built`, and `waiting_files` |
| `facts` | The latest reading of `sources`, `factory`, `copy`, `files`, `snowflake` and `live`. Each has `ok`, `time`, `data`, and `error` if it failed. |
| `checklist` | The last readiness check: `ready`, `time`, and `items` with `text`, `ok`, `fix` and `action` |
| `log` | Recent actions: `time`, `action`, `result`, `seconds`, `ok` |

A job has `kind`, `title`, `status` (`running`, `done` or `failed`), `seconds`,
`steps`, `result` and `error`.

## Doing

| Endpoint | Body | What it does |
|---|---|---|
| `POST /api/refresh` | `{"only": ["files"]}` or `{}` | Reads the real systems again |
| `POST /api/prepare` | `{"restore": true}` | Prepare demo. `restore` also puts back the original source data. |
| `POST /api/check` | `{}` | Check readiness. Changes nothing. |
| `POST /api/copy` | `{}` | Stage 2: builds the pipeline if Data Factory is empty, then runs `pl_full_copy` |
| `POST /api/load` | `{}` | Stage 4: creates the database, bronze tables and loaders, then loads the waiting files |
| `POST /api/build` | `{}` | Stage 5: creates silver and gold the first time, then runs `SILVER.BUILD()` |
| `POST /api/live` | `{"on": true, "minutes": 30}` or `{"on": false}` | Live mode |
| `POST /api/fix` | `{"action": "firewall"}` or `{"action": "signin"}` | Allows this computer, or signs in to Azure |
| `POST /api/restore` | `{}` | Admin: restores the original source data |
| `POST /api/rebuild` | `{"confirm": "rebuild", "restart": false}` | Admin: rebuilds everything. Carries on from where it stopped unless `restart` is `true`. |

Stages work only in order. A button pressed too early gets an error.

## Errors

Status `409` means the request can't be done now, `403` that it isn't allowed, and
`500` that something unexpected went wrong. The body is always:

```json
{ "error": { "message": "What went wrong", "fix": "What to do", "action": "firewall", "detail": "Technical detail" } }
```

`action` is something `POST /api/fix` can do, or `null`.

## Moving to a Cloudflare Worker

- A Worker can't use your `az login`. It would need its own Azure identity.
- The state in `local/panel_state.json` would need a small store, such as KV.
- Jobs run for minutes, so they would need something like Cloudflare Workflows.
- It would be reachable from the internet, so it would need a sign-in.

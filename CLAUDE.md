# Project rules

## Demo panel

- Start it by double-clicking `Start demo panel.cmd`, or run
  `.venv\Scripts\python panel\server.py`. It opens http://localhost:8765.
- The page talks to the backend only through the endpoints in `panel/API.md`. Update
  that file whenever an endpoint changes, and never send secrets to the page.
- Only the Snowflake pipes may load files into bronze. `COPY INTO` doesn't share their
  memory, so a file could load twice.
- Prepare demo deletes the `HEALTH_DEMO` database and everything inside Data Factory.
  Keep anything that must survive elsewhere, as the two apps are in `HEALTH_APPS`.
- Never run the Admin page's "Rebuild everything" without asking first.

## Notes

- Whenever a decision, client requirement, assumption, limitation, cost or open
  question comes up, update the matching Project notes page in the same commit.

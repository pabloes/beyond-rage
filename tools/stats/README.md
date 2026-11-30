# Beyond Rage · stats & leaderboard

Node 20 service with no dependencies. It is not shipped with the scene (`tools/` is in `.dclignore`).

## Deploy on CapRover

1. In CapRover, create an app (e.g. `beyond-rage-stats`) and enable HTTPS.
2. Under **App Configs → Persistent Directories**, map the path in the app `/data` to a named volume (e.g. `beyond-rage-stats-data`). Save.
3. Optional env vars: `RATE_LIMIT` (events per IP per minute, default 60) and `MAX_EVENTS_MB` (cap on `events.jsonl`, default 500). `PORT=80` and `DATA_DIR=/data` are set in the Dockerfile.
4. Deploy this folder: `cd tools/stats && caprover deploy` (it uses `captain-definition`), or upload a tar of the folder from **Deployment → Upload tar**.
5. Check `https://<app>/health` → `{"ok":true}`.

## API

- `POST /event` `{ type, userId, name?, runId?, data? }` (≤8 KB). Data required per type:
  - `enter`, `final_screen`: none
  - `progress`: `{ step: int, label?: string }` (stores the highest `step`)
  - `score`: `{ total: int, won: bool, continues?: int, time?: number, breakdown?: { coins, kills, combo, accuracy, time, lives } }`
  - `video_end`: `{ complete: bool }`
- `GET /leaderboard?limit=N` (default 20, max 100) → `{ leaderboard, totals }`
- `GET /`: public HTML page. `GET /health`: health check.

Data lives in `/data/events.jsonl` (raw events) and `/data/players.json` (per-player aggregate).

Local: `npm run dev` (port 8787, data in `.tmp-data/`).

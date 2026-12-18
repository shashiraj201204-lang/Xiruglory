# @XIRUSMODZ BR Rank Glory — Pure Flask API (Web UI OFF · Unlimited Requests)

## Features
- **Brand:** `@XIRUSMODZ` everywhere (fixed bio `@XIRUSMODZ`, terminal logs, service metadata)
- **Fixed Guest Name Template:** `xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸` — alphabets (`xɪʀᴜꜱ` & `ᴍᴏᴅᴢ`) are 100% **FIXED**, ONLY the superscript digits (`¹²³⁴⁵⁶⁷⁸⁹⁰`) randomize per bot (e.g., `xɪʀᴜꜱ⁴⁷ᴍᴏᴅᴢ²`, `xɪʀᴜꜱ⁰⁹ᴍᴏᴅᴢ⁵`)
- **Custom Region in `/launch`:** Pass `region` (`IND`, `BD`, `ID`, `SG`, `PK`, `VN`, `TH`, `BR`, `ME`, `NA`, `US`, `TW`, `RU`, `SAC`, `CIS`, `EU`, `LK`) via JSON, query string, or form-data
- **Ticket System:** Every `/launch` returns a unique `ticket` (`TKT-XXXXXXXX`) used for `/data`, `/stop`, `/start`, `/restart`, `/pause`, `/resume`
- **Single-Target + FIFO Queue:** Strictly 1 active target runs at a time; all others wait in queue and auto-start when the active target finishes
- **Auto-Complete (5 Consecutive No Match):** After 5 consecutive "no match found" timeouts, new matchmaking stops (`draining`), active UDP matches finish cleanly, final glory is locked, status becomes `completed`, and the next queued target starts automatically
- **Docker + Termux Ready:** Includes `Dockerfile`, `.dockerignore`, and safe async fallback when `multiprocessing`/`sem_open` is unavailable
- **No Web UI & No Request Limit:** Pure Flask JSON API

## Run Locally
```bash
pip install -r requirements.txt
python3 setup_udp.py build_ext --inplace  # Optional C speedup on Linux VPS
python3 app.py
```

## Run with Docker
```bash
docker build -t xirusmodz-api .
docker run -d --name xirusmodz-api --restart unless-stopped -p 25573:25573 xirusmodz-api
```

## Endpoints (8 Pure Flask APIs)
1. `POST/GET /launch` — `{"guild_id": "3057503429", "region": "IND", "count": 4}` -> returns `ticket`
2. `GET/POST /data/<ticket>` (`?refresh=1` for live Garena sync) -> full glory (`before_glory`, `after_glory`, `total_glory_given`), per-bot glory/matches/status, `consecutive_no_match`
3. `POST/GET /stop/<ticket>` — stop target (or remove from queue) & auto-start next queued target
4. `POST/GET /start/<ticket>` — start stopped/completed/failed/paused ticket
5. `POST/GET /restart/<ticket>` — restart workers & reset no-match streak
6. `POST/GET /pause/<ticket>` — pause ticket bots
7. `POST/GET /resume/<ticket>` — resume paused ticket bots
8. `GET /all` — total running, queued, completed, stopped, grand total glory, running ticket & queue list

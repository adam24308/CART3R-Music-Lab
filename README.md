# CART3R Music Lab

A self-hosted music-library web app: catalog search, playback, downloadable-track gating, five-band EQ and a two-deck DJ mixer.

## Important rights boundary
This app does not scrape Spotify, YouTube, or other services and cannot unlock their catalogs. Add only music you own, have licensed, or are otherwise authorized to distribute. A track is downloadable only when its `downloadable` flag is explicitly enabled by an authorized administrator. For commercial catalogs, integrate a licensed provider under its API and download rules.

## Run locally
Python 3.11+ recommended.

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set an admin token before starting:
```bash
# macOS/Linux
export ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Windows PowerShell
# $env:ADMIN_TOKEN = "use-a-long-random-secret"
uvicorn app:app --reload
```
Open http://127.0.0.1:8000

## Add an authorized track
```bash
curl -X POST http://127.0.0.1:8000/api/admin/tracks \
  -H "X-Admin-Token: $ADMIN_TOKEN" \
  -F "title=Example Track" -F "artist=Example Artist" \
  -F "album=Demo" -F "downloadable=true" \
  -F "rights_note=Owned recording; distribution permitted" \
  -F "file=@./example.mp3"
```
Set `downloadable=false` for stream-only content. Never mark a track downloadable unless the rights permit it.

## Tests / smoke checks
```bash
curl http://127.0.0.1:8000/api/health
curl "http://127.0.0.1:8000/api/tracks?q=example"
```
The app has a health endpoint and can be exercised through the API. For a production deployment, add automated integration tests, reverse-proxy TLS, rate limiting, malware/content scanning for uploads, backups, observability and a managed database.

## Architecture
- FastAPI: API, upload authorization and media delivery.
- SQLAlchemy: catalog metadata (SQLite locally; PostgreSQL recommended in production).
- Browser Web Audio API: per-deck EQ and gain, two-deck crossfader.
- Local `media/` directory: authorized audio files.

## Production hardening checklist
- Deploy behind HTTPS and a trusted reverse proxy.
- Use PostgreSQL and persistent object storage for media.
- Replace the shared admin token with user accounts, roles, rotation and audit logs.
- Add rate limits, upload quotas, file signature inspection and malware scanning.
- Add CSRF protection if cookie authentication is introduced.
- Configure backups, retention policies, monitoring and CDN/range delivery.
- Verify provider licensing and territory restrictions before adding a commercial catalog.

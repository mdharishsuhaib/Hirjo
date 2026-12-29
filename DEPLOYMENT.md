# Hirjo local and production runbook

Hirjo currently runs as a local loopback service. It is not deployed to a public host.

## Local development

```powershell
python -m recruitshield.web
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/).

## Local production-style process

Install a WSGI server if needed, then bind only to loopback unless a reverse proxy and HTTPS are configured:

```powershell
python -m pip install waitress
python -m waitress --listen=127.0.0.1:8765 recruitshield.web:app
```

## Required production controls before any public deployment

- HTTPS termination
- Host allow-list beyond loopback
- Secret key protection. `data/session.key` is local-only and must be rotated before any public deployment.
- Backup of `data/hirjo.db` and the evidence inbox
- Restore from the latest files in `backups/` after stopping the local server. Keep `backups/` private; do not publish reviewer databases or collected evidence.
- Monitoring through `/api/health` and `/api/monitor`
- No public claim of real-world accuracy

Local recovery copies the latest `hirjo-*.db` and `evidence-inbox-*.json` backups back into place. Recovery tests restore into a temporary inbox so collected cases are not overwritten during verification.

Do not expose the development server to the public internet.

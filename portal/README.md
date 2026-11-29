# Cyber Range Management Portal

Flask web portal for the classroom cyber range. Runs on the Jump Host (PC5).
Students log in, deploy their group's scenario and open VM consoles; lecturers
see every group, evaluate against a checklist, and reset environments.

It calls OpenStack through the restricted `cyberrange` cloud (the `portal-svc`
user), so the portal can only manage scenario stacks in its own project.

## Files

| File | Purpose |
|---|---|
| `app.py` | Flask routes: login, group dashboard, lecturer dashboard, evaluate, console, audit |
| `cyberrange.py` | OpenStack back end: deploy / status / servers / console / reset |
| `fake_backend.py` | In-memory stand-in for UI testing (`PORTAL_FAKE=1`) |
| `scenarios.py` | Scenario catalogue, roles, tasks, evaluation checklist |
| `db.py` | SQLite: users, groups, evaluations, audit log |
| `manage.py` | Admin CLI: init-db, add-user, import-csv, set-password, list-users |
| `templates/`, `static/` | Pages and stylesheet |

The `scenarios/` folder (the Heat templates) sits next to these files on PC5;
`cyberrange.py` reads the templates from there.

## Quick test with the fake back end (no OpenStack needed)

```bash
source ~/portal-venv/bin/activate
pip install flask
cd ~/portal
PORTAL_FAKE=1 python manage.py init-db
PORTAL_FAKE=1 python manage.py add-user ali   --name "Ali"   --role student --group 1
PORTAL_FAKE=1 python manage.py add-user drx   --name "Dr X"  --role lecturer
PORTAL_FAKE=1 flask --app app run --host 127.0.0.1 --port 5000
```

Open an SSH tunnel from your laptop and browse http://localhost:5000:
```
ssh -L 5000:127.0.0.1:5000 -J labadmin@192.168.10.11 labadmin@192.168.30.15
```
Log in as `ali` (deploy a scenario, watch it go Ready) and as `drx`
(see all groups, evaluate, reset). The fake back end marks a deploy "Ready"
after ~5 seconds.

## Real run (next step: nginx + HTTPS + console relay)

Covered in portal step 5. In short: gunicorn serves the app on 127.0.0.1:8000,
nginx terminates HTTPS on PC5's DMZ address and relays `/novnc/` to Nova's
console proxy, and the app runs as a systemd service.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PORTAL_FAKE` | unset | `1` uses the in-memory back end |
| `PORTAL_CLOUD` | `cyberrange` | clouds.yaml entry to use |
| `PORTAL_GROUPS` | `5` | number of groups |
| `PORTAL_DB` | `instance/portal.db` | SQLite path |
| `PORTAL_SECURE_COOKIES` | unset | `1` once HTTPS is in front |

Secrets (`instance/`, `clouds.yaml`) must never be committed to Git.

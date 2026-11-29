# Deploying Apex Core Banking

## 0. Before you start

- Never copy your local `db.sqlite3`, `media/` or `.env` to a server. They hold test data and test documents.
- Django 6.0 needs Python 3.12 or newer. This project was tested on 3.14.
- Serve the site over HTTPS only. Pick the host's HTTPS option or use certbot (section 2).

## 1. Settings (environment variables)

Set these in the `.env` file next to `manage.py`, or in the host's dashboard. `.env.example` lists them all.

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | New random key: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_ALLOWED_HOSTS` | Your domain, comma separated |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://yourdomain.com` |
| `DJANGO_HTTPS` | `1` (redirects to HTTPS, secure cookies, HSTS). Turn on only when HTTPS works. |
| `DJANGO_BEHIND_PROXY` | `1` when a proxy (nginx or the host) sits in front of gunicorn |
| `DJANGO_PROXY_COUNT` | Number of proxies in front of the app (usually `1`) |
| `DATABASE_URL` | `postgres://user:password@host:5432/dbname` |
| `DJANGO_MEDIA_ROOT` | A folder on a **persistent** disk for KYC and loan documents |
| `DJANGO_LOG_LEVEL` | `INFO` |

## 2. Plain Ubuntu server (24.04 or newer)

```bash
sudo apt update && sudo apt install -y python3-venv postgresql nginx git certbot python3-certbot-nginx
sudo -u postgres psql -c "CREATE USER bank WITH PASSWORD 'choose-a-strong-password';"
sudo -u postgres psql -c "CREATE DATABASE bank OWNER bank;"

sudo adduser --system --group --home /srv/bank bank
sudo -u bank git clone YOUR_REPO_URL /srv/bank/repo
sudo -u bank python3 -m venv /srv/bank/venv
sudo -u bank /srv/bank/venv/bin/pip install -r /srv/bank/repo/requirements.txt
sudo -u bank mkdir -m 700 /srv/bank/media
```

Create `/srv/bank/repo/bank_management/.env` (then `chmod 600` it) with the variables from section 1, for example
`DJANGO_MEDIA_ROOT=/srv/bank/media` and `DATABASE_URL=postgres://bank:PASSWORD@localhost:5432/bank`.
Set up HTTPS (below) first, then set `DJANGO_HTTPS=1`.

```bash
cd /srv/bank/repo/bank_management
sudo -u bank /srv/bank/venv/bin/python manage.py migrate
sudo -u bank /srv/bank/venv/bin/python manage.py collectstatic --noinput
sudo -u bank /srv/bank/venv/bin/python manage.py createsuperuser
```

`/etc/systemd/system/bank.service`:

```ini
[Unit]
Description=Apex Core Banking (gunicorn)
After=network.target postgresql.service

[Service]
User=bank
Group=bank
WorkingDirectory=/srv/bank/repo/bank_management
ExecStart=/srv/bank/venv/bin/gunicorn bank_management.wsgi --bind 127.0.0.1:8000 --workers 3 --access-logfile -
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now bank
```

`/etc/nginx/sites-available/bank` (link it into `sites-enabled`):

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    client_max_body_size 10m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        # Overwrite, do not append: a visitor must not be able to fake their address.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    # Do NOT add a /media/ location. Documents go through the permission-checked views only.
}
```

```bash
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d yourdomain.com
```

Then set `DJANGO_HTTPS=1` in `.env` and run `sudo systemctl restart bank`.

## 3. A hosting platform (Render, Railway and similar)

- The repo root has a `Procfile` and `requirements.txt`; Django lives in `bank_management/`.
- Build command: `pip install -r requirements.txt && cd bank_management && python manage.py collectstatic --noinput`
- Run once before each release: `cd bank_management && python manage.py migrate`
- Start command: the `Procfile` line. Health check path: `/healthz/`.
- Create a PostgreSQL database and copy its URL into `DATABASE_URL`.
- Set `DJANGO_BEHIND_PROXY=1`, and `DJANGO_PROXY_COUNT` to the number of proxies the host puts in front (check its docs; usually 1).
- Uploaded documents need a **persistent disk** mounted somewhere, with `DJANGO_MEDIA_ROOT` pointing at it. Without one, documents vanish on every redeploy. Object storage is not implemented in this project.

## 4. First-deploy checklist

1. `python manage.py check --deploy` shows only the optional HSTS subdomain and preload notes.
2. `https://yourdomain.com/healthz/` returns `{"status": "ok"}`.
3. Log in as the superuser. Create a customer and upload a KYC document. Open it, then check that a second customer gets a 404 on that document's URL.
4. `https://yourdomain.com/media/anything` returns 404.
5. Five wrong passwords on one username show "Too many failed attempts".
6. The audit log shows the visitor's real IP address, not 127.0.0.1. If it shows the proxy's address, `DJANGO_PROXY_COUNT` or the proxy header is wrong.
7. Run a backup and a restore test (section 5).

## 5. Backups and restore

Nightly backup (as the `bank` user, `sudo -u bank crontab -e`):
Needs `chmod +x deploy/backup.sh` once, and `pg_dump` on the server (installed with PostgreSQL). Copy the backup folder **off the server** regularly. A backup on the same disk does not survive losing the disk. The files contain customer documents, so keep the copy private and encrypted.

Restore test (do this once, into a scratch database, never over the live one):

```bash
sudo -u postgres psql -c "CREATE DATABASE bank_restore_test OWNER bank;"
pg_restore --no-owner -d "postgres://bank:PASSWORD@localhost:5432/bank_restore_test" /srv/bank/backups/db_STAMP.dump
mkdir /tmp/media_check && tar -xzf /srv/bank/backups/media_STAMP.tar.gz -C /tmp/media_check
```

Check that the tables have rows and the document files open. Then drop the scratch database and delete the temp folder. A real restore uses the same `pg_restore` with `--clean --if-exists` against the real database, with the app stopped.

## 6. Known limits

- The username lockout is per username. The IP limit stops one machine, not a botnet.
- `DJANGO_BEHIND_PROXY=1` is safe only when visitors cannot reach gunicorn directly, bypassing the proxy.
- HSTS is set to one hour. Raise `SECURE_HSTS_SECONDS` only after HTTPS has run cleanly for a while.
- The old `SECRET_KEY` is in git history. Never reuse it.
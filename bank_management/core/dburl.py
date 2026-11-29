from urllib.parse import parse_qs, unquote, urlparse

SCHEMES = ("postgres", "postgresql")


def database_from_url(url):
    """Turn postgres://user:pass@host:5432/dbname?sslmode=require into a Django DATABASES entry."""
    parsed = urlparse(url)
    if parsed.scheme not in SCHEMES:
        raise ValueError("DATABASE_URL must start with postgres:// or postgresql://")
    name = unquote(parsed.path.lstrip("/"))
    if not name:
        raise ValueError("DATABASE_URL has no database name")
    config = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": name,
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or ""),
        "CONN_MAX_AGE": 60,
    }
    sslmode = parse_qs(parsed.query).get("sslmode")
    if sslmode:
        config["OPTIONS"] = {"sslmode": sslmode[0]}
    return config
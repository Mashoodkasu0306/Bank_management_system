import ipaddress
import os


def client_ip(request):
    """The visitor's IP address.

    By default only REMOTE_ADDR is trusted, because X-Forwarded-For can be faked by the caller.
    Set DJANGO_BEHIND_PROXY=1 only when a trusted proxy in front of the app adds that header.
    Then the entry added by the proxy is used, counting from the RIGHT: the last entry for one
    proxy (DJANGO_PROXY_COUNT=1), the second from the right for two proxies, and so on.
    """
    if request is None:
        return None
    remote = request.META.get("REMOTE_ADDR") or None
    if os.environ.get("DJANGO_BEHIND_PROXY", "0") != "1":
        return remote
    try:
        count = max(1, int(os.environ.get("DJANGO_PROXY_COUNT", "1")))
    except ValueError:
        count = 1
    parts = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
    if len(parts) < count:
        return remote
    candidate = parts[-count]
    try:
        ipaddress.ip_address(candidate)
    except ValueError:
        return remote
    return candidate

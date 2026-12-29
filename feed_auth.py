"""Helpers for HTTP Basic authentication on upstream feed requests."""

from typing import Any, Mapping, Optional, Tuple
from urllib.parse import unquote, urlsplit, urlunsplit

BasicAuth = Tuple[str, str]


def split_url_credentials(url: str) -> Tuple[str, Optional[str], Optional[str]]:
    """Extract userinfo credentials from a URL and return the clean URL."""
    parsed = urlsplit(url)
    if "@" not in parsed.netloc:
        return url, None, None

    userinfo, _, hostinfo = parsed.netloc.rpartition("@")
    if ":" in userinfo:
        raw_username, raw_password = userinfo.split(":", 1)
    else:
        raw_username, raw_password = userinfo, ""

    clean_url = urlunsplit(
        (parsed.scheme, hostinfo, parsed.path, parsed.query, parsed.fragment)
    )
    return clean_url, unquote(raw_username), unquote(raw_password)


def parse_feed_credentials(
    data: Mapping[str, Any], raw_url: str
) -> Tuple[str, Optional[str], Optional[str]]:
    """Normalize URL-embedded or explicitly supplied feed credentials."""
    clean_url, url_username, url_password = split_url_credentials(raw_url)
    username = data.get("auth_username")
    password = data.get("auth_password")

    if username is None and url_username is not None:
        username = url_username
        if password is None:
            password = url_password

    if username == "":
        if password:
            raise ValueError("auth_username is required when auth_password is provided")
        username = None
        password = None
    elif username is None and password:
        raise ValueError("auth_username is required when auth_password is provided")

    if username is not None and not isinstance(username, str):
        username = str(username)
    if password is not None and not isinstance(password, str):
        password = str(password)

    return clean_url, username, password


def _url_origin(url: str) -> Optional[Tuple[str, str, Optional[int]]]:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        return None
    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").lower()
    if port is None:
        port = 443 if scheme == "https" else 80 if scheme == "http" else None
    return scheme, hostname, port


def basic_auth_for_url(
    feed_url: str,
    username: Optional[str],
    password: Optional[str],
    target_url: Optional[str] = None,
) -> Optional[BasicAuth]:
    """Return Basic auth credentials only for the feed's own origin."""
    if not username:
        return None

    origin = _url_origin(feed_url)
    target_origin = _url_origin(target_url or feed_url)
    if origin is None or target_origin is None or origin != target_origin:
        return None

    return username, password or ""

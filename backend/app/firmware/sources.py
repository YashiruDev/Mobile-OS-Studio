"""Which web addresses count as official. Adding a host is a code review decision."""

from urllib.parse import urlsplit

OFFICIAL_HOSTS = {"OPPO": ("oppo.com", "coloros.com")}

OFFICIAL_LINKS = [
    {"title": "OPPO system upgrade tool for Windows", "url": "https://www.oppo.com/en/rom/"},
    {"title": "OPPO software update support", "url": "https://support.oppo.com/in/software-update/"},
    {"title": "Android SDK Platform-Tools",
     "url": "https://developer.android.com/tools/releases/platform-tools"},
]


def is_official_url(url: str, manufacturer: str) -> bool:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or parts.username or parts.password or port not in (None, 443):
        return False
    host = (parts.hostname or "").lower()
    return any(host == d or host.endswith(f".{d}") for d in OFFICIAL_HOSTS.get(manufacturer.upper(), ()))

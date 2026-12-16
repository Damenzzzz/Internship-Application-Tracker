import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from backend.models import WEBSITE_PATTERN

LOGO_SOURCE = "https://icons.duckduckgo.com/ip3/{host}.ico"
LOGO_TYPES = frozenset({
    "image/gif", "image/jpeg", "image/png", "image/vnd.microsoft.icon", "image/webp", "image/x-icon",
})
MAX_LOGO_BYTES = 100_000
LOGO_TIMEOUT_SECONDS = 4.0
CACHE_SIZE = 512
HOST = re.compile(WEBSITE_PATTERN)


@dataclass(frozen=True)
class Logo:
    content: bytes
    media_type: str


_cache: dict[str, Logo | None] = {}


def download_logo(host: str) -> Logo | None:
    request = urllib.request.Request(LOGO_SOURCE.format(host=host), headers={"User-Agent": "internship-tracker"})
    try:
        with urllib.request.urlopen(request, timeout=LOGO_TIMEOUT_SECONDS) as response:
            media_type = response.headers.get_content_type()
            content = response.read(MAX_LOGO_BYTES + 1)
    except urllib.error.HTTPError:
        return None
    if media_type not in LOGO_TYPES or not content or len(content) > MAX_LOGO_BYTES:
        return None
    return Logo(content=content, media_type=media_type)


def find_logo(host: str) -> Logo | None:
    if not HOST.fullmatch(host):
        return None
    if host in _cache:
        return _cache[host]
    try:
        logo = download_logo(host)
    except OSError:
        return None
    if len(_cache) >= CACHE_SIZE:
        _cache.clear()
    _cache[host] = logo
    return logo

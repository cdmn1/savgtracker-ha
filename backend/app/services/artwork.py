import asyncio
import ipaddress
import socket
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.core.config import get_settings

MAX_IMAGE_BYTES = 8 * 1024 * 1024
ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


async def cache_cover_image(url: str) -> str:
    """Download one public HTTPS cover to the app's persistent artwork folder."""
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Artwork URL must be a public HTTPS URL")

    try:
        records = await asyncio.to_thread(
            socket.getaddrinfo, parsed.hostname, 443, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise ValueError("Artwork host could not be resolved") from exc
    addresses = {record[4][0] for record in records}
    if not addresses or any(not ipaddress.ip_address(item).is_global for item in addresses):
        raise ValueError("Artwork host did not resolve to a public address")

    settings = get_settings()
    folder = Path(settings.artwork_dir)
    folder.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(20.0, connect=8.0),
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "SAVGTracker/0.1 artwork cache"},
    ) as client:
        async with client.stream("GET", url) as response:
            if response.is_redirect or response.status_code != 200:
                raise ValueError(f"Artwork host returned HTTP {response.status_code}")
            content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
            extension = ALLOWED_TYPES.get(content_type)
            if not extension:
                raise ValueError("The source did not return a supported image format")
            length = response.headers.get("content-length")
            if length and length.isdigit() and int(length) > MAX_IMAGE_BYTES:
                raise ValueError("Artwork image exceeds the 8 MB limit")
            temporary = folder / f".{uuid.uuid4().hex}.part"
            final_name = f"{uuid.uuid4().hex}{extension}"
            final_path = folder / final_name
            size = 0
            try:
                with temporary.open("wb") as stream:
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_IMAGE_BYTES:
                            raise ValueError("Artwork image exceeds the 8 MB limit")
                        stream.write(chunk)
                temporary.replace(final_path)
            finally:
                temporary.unlink(missing_ok=True)
    return final_name

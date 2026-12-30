"""Keeps the crawler away from private networks."""

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit


async def ensure_public_address(url: str) -> None:
    """Rejects non-public destinations before sending a URL to the crawler."""
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Competitor URL must use http or https and include a hostname")
    if parsed.username or parsed.password:
        raise ValueError("Competitor URL must not contain credentials")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".localhost") or hostname.endswith(".local"):
        raise ValueError("Local network targets cannot be monitored")
    try:
        addresses = await asyncio.to_thread(
            lambda: {
                item[4][0]
                for item in socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
            }
        )
    except OSError as exc:
        raise ValueError("Competitor hostname could not be resolved") from exc
    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise ValueError("Competitor URL must resolve only to public IP addresses")

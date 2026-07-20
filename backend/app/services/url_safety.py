import ipaddress
import logging
import socket
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

ALLOWED_SCHEMES = {"http", "https"}

# Ports that are never legitimate scrape targets even if the host is public.
BLOCKED_PORTS = {22, 25, 3306, 5432, 6379, 9200, 11211, 27017}


class UnsafeUrlError(Exception):
    pass


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (ip.version == 6 and ip.ipv4_mapped is not None and _is_blocked_ip(ip.ipv4_mapped))
    )


def validate_public_url(url: str) -> None:
    """Raise UnsafeUrlError unless url is a well-formed http(s) URL that resolves
    only to public, routable IP addresses. Call this both at submission time and
    again immediately before every network fetch (including each redirect hop) to
    protect against DNS rebinding between the two checks."""
    parsed = urlparse(url)

    if parsed.scheme not in ALLOWED_SCHEMES:
        raise UnsafeUrlError(f"URL scheme '{parsed.scheme}' is not allowed")

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeUrlError("URL has no hostname")

    port = parsed.port
    if port is not None and port in BLOCKED_PORTS:
        raise UnsafeUrlError(f"Port {port} is not allowed")

    try:
        addr_infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise UnsafeUrlError(f"Could not resolve host '{hostname}': {e}")

    if not addr_infos:
        raise UnsafeUrlError(f"Host '{hostname}' did not resolve to any address")

    for family, _, _, _, sockaddr in addr_infos:
        raw_ip = sockaddr[0]
        try:
            ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            raise UnsafeUrlError(f"Could not parse resolved address '{raw_ip}'")
        if _is_blocked_ip(ip):
            logger.warning(f"Blocked SSRF attempt: {url} resolved to {ip}")
            raise UnsafeUrlError(f"Host '{hostname}' resolves to a disallowed address ({ip})")

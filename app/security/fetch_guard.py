"""Fetch public web pages safely and politely.

Addresses come from feeds, from search results and from links people paste, so none of them
can be trusted. The app also has an Azure identity, which a crafted link could try to reach.
Every fetch, and every redirect, is checked before a connection opens:

- only http and https, on their usual ports, with no user name in the address
- only public addresses, and the connection goes to the exact address that was checked
- robots.txt, including a site's wish not to be read by AI
- one request at a time to each site, and Retry-After
- a limit on size and on time
"""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

AGENT = "DailyNewsBrief/1.0 (personal news reader for one person)"
ROBOT_NAME = "DailyNewsBrief"

# Azure answers its own machines on these. The first looks like an ordinary public address.
AZURE_INTERNAL = {ipaddress.ip_address("168.63.129.16"), ipaddress.ip_address("169.254.169.254")}

Resolver = Callable[[str, int], Awaitable[list[str]]]


class Blocked(Exception):
    """This address must not, or should not, be fetched."""


class FetchFailed(Exception):
    """The site didn't answer properly. Trying again later may work."""


@dataclass
class Page:
    url: str
    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def text(self) -> str:
        kind = self.headers.get("content-type", "")
        charset = kind.split("charset=")[-1].split(";")[0].strip("\"' ") if "charset=" in kind else ""
        for name in (charset, "utf-8"):
            if name:
                try:
                    return self.body.decode(name)
                except (LookupError, UnicodeDecodeError):
                    continue
        return self.body.decode("utf-8", errors="replace")


@dataclass
class Site:
    """What we remember about one host while the app runs."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_request: float = 0.0
    wait_until: float = 0.0
    robots: RobotFileParser | None = None
    ai_welcome: bool = True
    robots_checked: float = 0.0


async def system_resolver(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    found = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(str(entry[4][0]) for entry in found))


def allows_ai_input(robots: str) -> bool:
    """Read the Content-Signal lines that apply to everyone. Only a clear "no" counts."""
    for_everyone = False
    in_names = False
    for line in robots.splitlines():
        name, _, value = line.split("#")[0].partition(":")
        name, value = name.strip().lower(), value.strip().lower()
        if name == "user-agent":
            for_everyone = value == "*" or (in_names and for_everyone)
            in_names = True
        elif name:
            in_names = False
            if name == "content-signal" and for_everyone and re.search(r"ai-input\s*=\s*no", value):
                return False
    return True


def is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address):
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner:
            ip = inner
    return ip.is_global and not ip.is_multicast and ip not in AZURE_INTERNAL


class Fetcher:
    def __init__(
        self,
        resolver: Resolver = system_resolver,
        transport: httpx.AsyncBaseTransport | None = None,
        pause: float = 1.0,
    ) -> None:
        self._resolve = resolver
        self._client = httpx.AsyncClient(transport=transport, follow_redirects=False)
        self._sites: dict[str, Site] = defaultdict(Site)
        self._pause = pause

    async def close(self) -> None:
        await self._client.aclose()

    async def get(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        max_bytes: int = 6_000_000,
        timeout: float = 25,
        obey_robots: bool = True,
        newest_part: bool = False,
        post: dict[str, Any] | None = None,
    ) -> Page:
        """Fetch one address. Raises Blocked or FetchFailed.

        With newest_part, a page over the limit is cut short instead of refused. That suits
        feeds, which put new entries first and can run to thousands of old ones. With post, that
        data is sent as JSON, for the few lists that only answer a POST.
        """
        for _ in range(6):
            page = await self._one(url, headers or {}, max_bytes, timeout, obey_robots, newest_part, post)
            if page.status not in (301, 302, 303, 307, 308):
                return page
            url = urljoin(url, page.headers.get("location", ""))
        raise FetchFailed("too many redirects")

    async def _one(
        self,
        url: str,
        headers: dict[str, str],
        limit: int,
        timeout: float,
        robots: bool,
        cut: bool,
        post: dict[str, Any] | None,
    ) -> Page:
        address = await self.check(url)
        site = self._sites[urlsplit(url).hostname or ""]
        async with site.lock:
            if site.wait_until > time.monotonic():
                raise FetchFailed("the site asked us to wait")
            try:
                # The time limit starts here, so waiting in line for a site doesn't count.
                async with asyncio.timeout(timeout):
                    if robots and not await self._allowed(site, url, address):
                        raise Blocked("robots.txt doesn't allow this page")
                    if robots and not site.ai_welcome:
                        raise Blocked("the site asks AI tools not to read it")
                    await asyncio.sleep(max(0.0, site.last_request + self._pause - time.monotonic()))
                    page = await self._send(url, address, headers, limit, cut, post)
            except TimeoutError:
                raise FetchFailed(f"no answer in {timeout:.0f} seconds") from None
            except httpx.HTTPError as error:
                raise FetchFailed(type(error).__name__) from None
            finally:
                site.last_request = time.monotonic()
            if page.status in (429, 503):
                wait = page.headers.get("retry-after", "")
                site.wait_until = time.monotonic() + (float(wait) if wait.isdigit() else 60)
            return page

    async def check(self, url: str) -> str:
        """Return the address to connect to, or raise Blocked."""
        parts = urlsplit(url)
        try:
            port = parts.port or (443 if parts.scheme == "https" else 80)
        except ValueError:
            raise Blocked("not a valid address") from None
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise Blocked("only http and https addresses are allowed")
        if parts.username or parts.password or port not in (80, 443):
            raise Blocked("this kind of address isn't allowed")
        try:
            found = await self._resolve(parts.hostname, port)
        except (OSError, UnicodeError):
            raise FetchFailed("the site's name wasn't found") from None
        # If any answer is private, treat the whole name as hostile.
        if not found or not all(is_public(ip) for ip in found):
            raise Blocked("this address isn't on the public internet")
        return next((ip for ip in found if ":" not in ip), found[0])

    async def _allowed(self, site: Site, url: str, address: str) -> bool:
        if not site.robots or time.monotonic() - site.robots_checked > 86_400:
            parts = urlsplit(url)
            parser = RobotFileParser()
            try:
                page = await self._send(f"{parts.scheme}://{parts.netloc}/robots.txt", address, {}, 500_000)
                hops = 0
                while page.status in (301, 302, 307, 308) and hops < 3:
                    target = urljoin(page.url, page.headers.get("location", ""))
                    page = await self._send(target, await self.check(target), {}, 500_000)
                    hops += 1
                rules = page.text if page.status == 200 else ""
                parser.parse(rules.splitlines())
                site.ai_welcome = allows_ai_input(rules)
            except (httpx.HTTPError, FetchFailed):
                parser.parse([])
            site.robots, site.robots_checked = parser, time.monotonic()
        return site.robots.can_fetch(ROBOT_NAME, url)

    async def _send(
        self,
        url: str,
        address: str,
        headers: dict[str, str],
        limit: int,
        cut: bool = False,
        post: dict[str, Any] | None = None,
    ) -> Page:
        """Connect to the address that was checked, while still asking for the site by name."""
        target = httpx.URL(url)
        host = target.host
        request = self._client.build_request(
            "GET" if post is None else "POST",
            target.copy_with(host=address),
            json=post,
            headers={
                "User-Agent": AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "en",
                **headers,
                "Host": target.netloc.decode("ascii"),
                # The client files open connections by address, and many sites share one. A host refuses
                # a request that arrives on its neighbour's connection, so every request gets its own.
                "Connection": "close",
            },
            extensions={"sni_hostname": host},
            timeout=httpx.Timeout(20, connect=10),
        )
        reply = await self._client.send(request, stream=True)
        try:
            body = bytearray()
            async for chunk in reply.aiter_bytes():
                body += chunk
                if len(body) > limit:
                    if cut:
                        break
                    raise FetchFailed("the page is too large")
        finally:
            await reply.aclose()
        return Page(url, reply.status_code, dict(reply.headers), bytes(body))

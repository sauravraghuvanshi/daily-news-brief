"""The fetch guard: what must never be fetched, and how to be polite about the rest."""

import asyncio
import contextlib
import json
import re

import httpx
import pytest

from app.security.fetch_guard import Blocked, Fetcher, FetchFailed, allows_ai_input, is_public
from tests.conftest import fetcher


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "172.16.3.4", "192.168.1.1", "169.254.169.254", "168.63.129.16", "0.0.0.0",
     "100.64.0.1", "::1", "fe80::1", "fc00::1", "::ffff:169.254.169.254", "224.0.0.1"],
)  # fmt: skip
def test_private_and_internal_addresses_are_not_public(address):
    assert not is_public(address)


def test_ordinary_addresses_are_public():
    assert is_public("93.184.216.34") and is_public("2606:2800:220:1:248:1893:25c8:1946")


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/a",
        "http://user:pass@example.com/",
        "https://example.com:8443/",
        "http://",
        "gopher://x",
    ],
)
def test_other_kinds_of_address_are_refused(url):
    with pytest.raises(Blocked):
        asyncio.run(fetcher({}).get(url))


def test_a_name_that_points_inside_is_refused():
    async def inside(host, port):
        return ["93.184.216.34", "169.254.169.254"]

    with pytest.raises(Blocked):
        asyncio.run(fetcher({"https://sneaky.example/": "hi"}, inside).get("https://sneaky.example/"))


def test_every_redirect_is_checked_again():
    async def resolve(host, port):
        return ["10.0.0.9"] if host == "inside.example" else ["93.184.216.34"]

    away = httpx.Response(302, headers={"location": "http://inside.example/token"})
    with pytest.raises(Blocked):
        asyncio.run(fetcher({"https://news.example/a": away}, resolve).get("https://news.example/a"))


def test_the_connection_goes_to_the_address_that_was_checked():
    seen = {}

    def reply(request):
        seen.update(
            host=request.url.host, header=request.headers["host"], sni=request.extensions.get("sni_hostname")
        )
        return httpx.Response(200, text="ok")

    from app.security.fetch_guard import Fetcher
    from tests.conftest import public

    asyncio.run(Fetcher(public, httpx.MockTransport(reply), pause=0).get("https://news.example/a"))
    assert seen == {"host": "93.184.216.34", "header": "news.example", "sni": "news.example"}


def test_two_sites_at_one_address_never_share_a_connection():
    """A host refuses a request for one site that arrives on another site's connection."""
    connections = []

    async def serve(reader, writer):
        connections.append(names := [])
        with contextlib.suppress(asyncio.IncompleteReadError, ConnectionError):
            while True:
                head = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
                names.append(re.search(r"host: ([\w.]+)", head)[1])
                writer.write(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\nok")
                await writer.drain()
        writer.close()

    async def ask_both():
        async with await asyncio.start_server(serve, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            guard = Fetcher()
            for site in ("one.example", "two.example"):
                await guard._send(f"http://{site}:{port}/", "127.0.0.1", {}, 1000)
            await guard.close()

    asyncio.run(ask_both())
    assert connections == [["one.example"], ["two.example"]]


def test_robots_rules_are_followed():
    pages = {
        "https://a.example/robots.txt": "User-agent: *\nDisallow: /private/",
        "https://a.example/private/x": "no",
        "https://a.example/ok": "yes",
    }
    site = fetcher(pages)
    assert asyncio.run(site.get("https://a.example/ok")).text == "yes"
    with pytest.raises(Blocked):
        asyncio.run(fetcher(pages).get("https://a.example/private/x"))


def test_a_site_can_ask_ai_tools_not_to_read_it():
    assert not allows_ai_input("User-agent: *\nContent-Signal: search=yes, ai-input=no\nAllow: /")
    assert allows_ai_input("User-agent: *\nContent-Signal: ai-input=yes")
    assert allows_ai_input("User-agent: OtherBot\nContent-Signal: ai-input=no\n\nUser-agent: *\nAllow: /")


def test_a_large_page_is_refused_unless_only_the_start_is_wanted():
    pages = {"https://a.example/big": "x" * 5000}
    with pytest.raises(FetchFailed):
        asyncio.run(fetcher(pages).get("https://a.example/big", max_bytes=1000))
    page = asyncio.run(fetcher(pages).get("https://a.example/big", max_bytes=1000, newest_part=True))
    assert len(page.body) >= 1000


def test_a_busy_site_is_left_alone_for_a_while():
    async def twice():
        site = fetcher({"https://a.example/x": httpx.Response(429, headers={"retry-after": "120"})})
        assert (await site.get("https://a.example/x")).status == 429
        with pytest.raises(FetchFailed, match="wait"):
            await site.get("https://a.example/x")

    asyncio.run(twice())


def test_a_list_that_needs_a_post_gets_one():
    seen = []

    async def public(host, port):
        return ["93.184.216.34"]

    def reply(request):
        seen.append((request.method, request.url.path, json.loads(request.content or "null")))
        return httpx.Response(200, json={})

    guard = Fetcher(public, httpx.MockTransport(reply), pause=0)
    asyncio.run(guard.get("https://news.example/list", post={"page": 1}))
    assert seen == [("GET", "/robots.txt", None), ("POST", "/list", {"page": 1})]

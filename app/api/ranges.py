"""Serve audio in pieces.

Players skip by asking for part of a file. Apple Podcasts won't play a feed whose server can't do
this, and neither will some browsers.
"""

from __future__ import annotations

import re
from email.utils import format_datetime

from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from ..store.blobs import Blobs


def send_file(blobs: Blobs, name: str, kind: str, request: Request, private: bool = True) -> Response:
    facts = blobs.stat(name)
    if facts is None:
        raise HTTPException(404, "Not found")
    headers = {
        "Accept-Ranges": "bytes",
        "ETag": facts.etag,
        "Last-Modified": format_datetime(facts.changed, usegmt=True),
        "Cache-Control": "private, max-age=3600" if private else "public, max-age=3600",
    }
    if request.headers.get("if-none-match") == facts.etag:
        return Response(status_code=304, headers=headers)
    start, end, status = 0, facts.size - 1, 200
    asked = request.headers.get("range", "")
    if asked and request.headers.get("if-range", facts.etag) == facts.etag:
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", asked.strip())
        if match and (match[1] or match[2]):
            if match[1]:
                start = int(match[1])
                end = min(int(match[2]), end) if match[2] else end
            else:  # the last so many bytes
                start = max(0, facts.size - int(match[2]))
            if start > end or start >= facts.size:
                return Response(
                    status_code=416, headers={**headers, "Content-Range": f"bytes */{facts.size}"}
                )
            status = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{facts.size}"
    headers["Content-Length"] = str(end - start + 1)
    if request.method == "HEAD":
        return Response(status_code=status, headers=headers, media_type=kind)
    return StreamingResponse(blobs.stream(name, start, end - start + 1), status, headers, kind)

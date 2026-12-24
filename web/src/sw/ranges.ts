/** Byte ranges for saved audio. Players ask for a file in pieces, and Safari won't play without it. */

export interface Range {
  start: number;
  end: number;
}

/** Null means "send the whole file". "bad" means the range is outside the file. */
export function parseRange(header: string | null, size: number): Range | 'bad' | null {
  const match = /^bytes=(\d*)-(\d*)$/.exec(header?.trim() ?? '');
  if (!match) return null;
  const [, from = '', to = ''] = match;
  if (!from && !to) return null;
  if (!from) {
    // "-500" asks for the last 500 bytes.
    const last = Number(to);
    return last && size ? { start: Math.max(0, size - last), end: size - 1 } : 'bad';
  }
  const start = Number(from);
  const end = to ? Math.min(Number(to), size - 1) : size - 1;
  if (start >= size) return 'bad';
  return start > end ? null : { start, end };
}

/** Answers a request for all or part of a saved file. */
export function answerRange(header: string | null, body: Blob, type: string): Response {
  const headers = { 'Accept-Ranges': 'bytes', 'Content-Type': type, 'Cache-Control': 'no-store' };
  const range = parseRange(header, body.size);
  if (range === 'bad') {
    return new Response(null, { status: 416, headers: { ...headers, 'Content-Range': `bytes */${body.size}` } });
  }
  if (!range) {
    return new Response(body, { status: 200, headers: { ...headers, 'Content-Length': String(body.size) } });
  }
  const { start, end } = range;
  return new Response(body.slice(start, end + 1, type), {
    status: 206,
    headers: {
      ...headers,
      'Content-Length': String(end - start + 1),
      'Content-Range': `bytes ${start}-${end}/${body.size}`,
    },
  });
}

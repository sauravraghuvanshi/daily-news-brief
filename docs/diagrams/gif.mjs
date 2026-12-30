// Reads PNG screenshots and writes an animated GIF, with nothing but Node.
import { inflateSync } from 'node:zlib';

/** One number for each pixel: 0xRRGGBB. */
export function readPng(file) {
  let at = 8;
  let width = 0;
  let height = 0;
  let channels = 3;
  const parts = [];
  while (at < file.length) {
    const size = file.readUInt32BE(at);
    const kind = file.toString('latin1', at + 4, at + 8);
    const data = file.subarray(at + 8, at + 8 + size);
    if (kind === 'IHDR') [width, height, channels] = [data.readUInt32BE(0), data.readUInt32BE(4), data[9] === 6 ? 4 : 3];
    if (kind === 'IDAT') parts.push(data);
    at += size + 12;
  }
  const raw = inflateSync(Buffer.concat(parts));
  const stride = width * channels;
  const pixels = new Uint32Array(width * height);
  let above = new Uint8Array(stride);
  for (let y = 0; y < height; y++) {
    const start = y * (stride + 1);
    const filter = raw[start];
    const row = raw.subarray(start + 1, start + 1 + stride);
    for (let i = 0; i < stride; i++) {
      const left = i >= channels ? row[i - channels] : 0;
      const up = above[i];
      if (filter === 1) row[i] += left;
      else if (filter === 2) row[i] += up;
      else if (filter === 3) row[i] += (left + up) >> 1;
      else if (filter === 4) {
        const corner = i >= channels ? above[i - channels] : 0;
        const [a, b, c] = [Math.abs(up - corner), Math.abs(left - corner), Math.abs(left + up - 2 * corner)];
        row[i] += a <= b && a <= c ? left : b <= c ? up : corner;
      }
    }
    for (let x = 0, i = 0; x < width; x++, i += channels) pixels[y * width + x] = (row[i] << 16) | (row[i + 1] << 8) | row[i + 2];
    above = row;
  }
  return { width, height, pixels };
}

const apart = (a, b) => {
  const [r, g, u] = [(a >> 16) - (b >> 16), ((a >> 8) & 255) - ((b >> 8) & 255), (a & 255) - (b & 255)];
  return 3 * r * r + 5 * g * g + 2 * u * u;
};

/** Up to 255 colours: the flat ones as they are, then whichever is most used and worst served. */
function palette(samples) {
  const count = new Uint32Array(1 << 24);
  for (const { pixels } of samples) for (const colour of pixels) count[colour]++;
  let rest = [];
  count.forEach((used, colour) => used && rest.push({ colour, used, far: Infinity }));
  rest = rest.sort((a, b) => b.used - a.used).slice(0, 30000);
  const chosen = [];
  while (chosen.length < 255 && rest.length) {
    let best = 0;
    let most = -1;
    rest.forEach((c, n) => {
      const need = c.far === Infinity ? c.used * 1e9 : c.far * Math.sqrt(c.used);
      if (need > most) [most, best] = [need, n];
    });
    if (most === 0) break;
    const { colour } = rest[best];
    chosen.push(colour);
    for (const c of rest) c.far = Math.min(c.far, apart(c.colour, colour));
  }
  const nearest = new Int16Array(1 << 24).fill(-1);
  return {
    chosen,
    index(colour) {
      if (nearest[colour] < 0) {
        let least = Infinity;
        chosen.forEach((c, n) => {
          const d = apart(c, colour);
          if (d < least) [least, nearest[colour]] = [d, n];
        });
      }
      return nearest[colour];
    },
  };
}

const CLEAR = 256;
const table = new Int16Array(1 << 20);

/** GIF's own compression. */
function squeeze(bytes) {
  const out = [];
  let [bits, held, wide, next] = [0, 0, 9, CLEAR + 2];
  const put = (code) => {
    held |= code << bits;
    bits += wide;
    while (bits >= 8) {
      out.push(held & 255);
      held >>>= 8;
      bits -= 8;
    }
  };
  table.fill(-1);
  put(CLEAR);
  let run = bytes[0];
  for (let i = 1; i < bytes.length; i++) {
    const key = (run << 8) | bytes[i];
    if (table[key] >= 0) {
      run = table[key];
      continue;
    }
    put(run);
    if (next < 4096) {
      table[key] = next;
      if (next++ === 1 << wide && wide < 12) wide++;
    } else {
      put(CLEAR);
      table.fill(-1);
      [wide, next] = [9, CLEAR + 2];
    }
    run = bytes[i];
  }
  put(run);
  put(CLEAR + 1);
  if (bits) out.push(held & 255);
  const blocks = [8];
  for (let i = 0; i < out.length; i += 255) blocks.push(Math.min(255, out.length - i), ...out.slice(i, i + 255));
  return Buffer.from([...blocks, 0]);
}

const two = (n) => [n & 255, n >> 8];

/** frames: [{ png, ms }]. Each frame stores only what changed, so a still background costs nothing. */
export function writeGif(frames) {
  const pictures = [...new Set(frames.map((f) => f.png))];
  const every = Math.max(1, Math.floor(pictures.length / 12));
  const samples = pictures.filter((_, n) => n % every === 0).map(readPng);
  const { width, height } = samples[0];
  const colours = palette(samples);
  const read = new Map(pictures.map((png) => [png, Uint8Array.from(readPng(png).pixels, (c) => colours.index(c))]));
  const known = new Map(); // the same change comes back many times, so work it out once
  const table3 = Buffer.alloc(768);
  colours.chosen.forEach((c, n) => table3.set([c >> 16, (c >> 8) & 255, c & 255], n * 3));
  const parts = [Buffer.from('GIF89a'), Buffer.from([...two(width), ...two(height), 0xf7, 0, 0]), table3];
  parts.push(Buffer.from([0x21, 0xff, 11]), Buffer.from('NETSCAPE2.0'), Buffer.from([3, 1, 0, 0, 0]));
  const change = (shown, now) => {
    let [left, right, top, bottom] = [width, -1, height, -1];
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if (shown && shown[y * width + x] === now[y * width + x]) continue;
        if (x < left) left = x;
        if (x > right) right = x;
        if (y < top) top = y;
        bottom = y;
      }
    }
    if (right < 0) return null; // nothing moved
    const [w, h] = [right - left + 1, bottom - top + 1];
    const bytes = new Uint8Array(w * h);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const at = (y + top) * width + x + left;
        bytes[y * w + x] = shown && shown[at] === now[at] ? 255 : now[at];
      }
    }
    return [Buffer.from([0x2c, ...two(left), ...two(top), ...two(w), ...two(h), 0]), squeeze(bytes)];
  };
  const stay = (ms) => Buffer.from([0x21, 0xf9, 4, 0x05, ...two(Math.round(ms / 10)), 255, 0]);
  let last = null;
  const shots = [];
  for (const { png, ms } of frames) {
    const key = last ? pictures.indexOf(last) * pictures.length + pictures.indexOf(png) : -1;
    if (!known.has(key)) known.set(key, change(last && read.get(last), read.get(png)));
    const image = known.get(key);
    if (image) shots.push({ image, ms });
    else shots.at(-1).ms += ms;
    last = png;
  }
  for (const { image, ms } of shots) parts.push(stay(ms), ...image);
  return Buffer.concat([...parts, Buffer.from([0x3b])]);
}

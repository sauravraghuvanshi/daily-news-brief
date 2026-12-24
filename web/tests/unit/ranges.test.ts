import assert from 'node:assert/strict';
import { test } from 'node:test';
import { answerRange, parseRange } from '../../src/sw/ranges.ts';

test('reads every form of range a player sends', () => {
  assert.deepEqual(parseRange('bytes=0-1', 1000), { start: 0, end: 1 });
  assert.deepEqual(parseRange('bytes=500-', 1000), { start: 500, end: 999 });
  assert.deepEqual(parseRange('bytes=500-5000', 1000), { start: 500, end: 999 });
  assert.deepEqual(parseRange('bytes=-200', 1000), { start: 800, end: 999 });
  assert.deepEqual(parseRange('bytes=-5000', 1000), { start: 0, end: 999 });
});

test('sends the whole file when the range makes no sense', () => {
  for (const header of [null, '', 'bytes=-', 'bytes=5-2', 'items=0-5', 'bytes=0-1,5-9']) {
    assert.equal(parseRange(header, 1000), null, String(header));
  }
});

test('refuses a range outside the file', () => {
  assert.equal(parseRange('bytes=1000-', 1000), 'bad');
  assert.equal(parseRange('bytes=-0', 1000), 'bad');
});

const file = new Blob(['0123456789']);

test('answers part of a file with 206 and says which part', async () => {
  const reply = answerRange('bytes=2-5', file, 'audio/mpeg');
  assert.equal(reply.status, 206);
  assert.equal(reply.headers.get('Content-Range'), 'bytes 2-5/10');
  assert.equal(reply.headers.get('Content-Length'), '4');
  assert.equal(await reply.text(), '2345');
  assert.equal(await answerRange('bytes=-3', file, 'audio/mpeg').text(), '789');
});

test('answers the whole file with 200, and an impossible range with 416', async () => {
  const whole = answerRange(null, file, 'audio/mpeg');
  assert.equal(whole.status, 200);
  assert.equal(whole.headers.get('Accept-Ranges'), 'bytes');
  assert.equal(await whole.text(), '0123456789');
  const bad = answerRange('bytes=10-', file, 'audio/mpeg');
  assert.equal(bad.status, 416);
  assert.equal(bad.headers.get('Content-Range'), 'bytes */10');
});

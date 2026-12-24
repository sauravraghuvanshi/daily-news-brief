import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  atTime,
  clock,
  counter,
  dayMonth,
  dayOf,
  dayWord,
  duration,
  longDay,
  onDay,
  spoken,
  stretch,
  when,
} from '../../src/lib/dates.ts';

const INDIA = 'Asia/Kolkata';
const now = new Date('2027-01-06T02:35:00Z'); // Wednesday 6 January, 8:05 am in India.

test("a moment belongs to the day in the reader's own zone", () => {
  assert.equal(dayOf('2027-01-05T20:00:00Z', INDIA), '2027-01-06');
  assert.equal(dayOf('2027-01-05T20:00:00Z', 'America/New_York'), '2027-01-05');
  assert.equal(dayOf('2027-01-05', INDIA), '2027-01-05');
});

test('times read naturally, including midnight and noon', () => {
  assert.equal(clock('2027-01-06T01:42:00Z', INDIA), '7:12 am');
  assert.equal(clock('2027-01-05T18:30:00Z', INDIA), '12:00 am');
  assert.equal(clock('2027-01-06T07:00:00Z', INDIA), '12:30 pm');
});

test('older moments carry their day, and their year when it changed', () => {
  assert.equal(when('2027-01-06T01:42:00Z', INDIA, now), '7:12 am');
  assert.equal(when('2027-01-05T01:42:00Z', INDIA, now), 'yesterday at 7:12 am');
  assert.equal(when('2027-01-04T01:42:00Z', INDIA, now), '4 January at 7:12 am');
  assert.equal(when('2026-12-30T01:42:00Z', INDIA, now), '30 December 2026 at 7:12 am');
  assert.equal(dayWord('2027-01-05T09:00:00Z', INDIA, now), 'yesterday');
  assert.equal(dayMonth('2026-12-30', now), '30 December 2026');
  assert.equal(longDay('2027-01-06', now), 'Wednesday 6 January');
});

test('times read naturally after a verb', () => {
  assert.equal(atTime('2027-01-06T01:42:00Z', INDIA, now), 'at 7:12 am');
  assert.equal(atTime('2027-01-05T17:37:00Z', INDIA, now), 'yesterday at 11:07 pm');
  assert.equal(atTime('2027-01-04T01:42:00Z', INDIA, now), 'on 4 January at 7:12 am');
  assert.equal(onDay('2027-01-04T01:42:00Z', INDIA, now), 'on 4 January');
});

test('a day without a time never gets one, and text that is not a date is left alone', () => {
  assert.equal(when('2027-01-05', INDIA, now), 'yesterday');
  assert.equal(atTime('2027-01-04', INDIA, now), 'on 4 January');
  for (const text of ['', 'not stated', '2026-12', '2026-13-45']) {
    assert.equal(dayMonth(text, now), text);
    assert.equal(longDay(text, now), text);
    assert.equal(when(text, INDIA, now), text);
    assert.equal(atTime(text, INDIA, now), text);
    assert.equal(dayWord(text, INDIA, now), text);
  }
});

test('a stretch of time names the day once unless it crosses midnight', () => {
  assert.equal(stretch('2027-01-05T08:40:00Z', '2027-01-05T11:50:00Z', INDIA, now), '5 January, 2:10 pm to 5:20 pm');
  assert.equal(
    stretch('2027-01-04T17:30:00Z', '2027-01-04T19:30:00Z', INDIA, now),
    '4 January at 11:00 pm to 5 January at 1:00 am',
  );
});

test('an unknown zone falls back to the device instead of failing', () => {
  assert.match(clock('2027-01-06T01:42:00Z', 'Mars/Olympus'), /^\d{1,2}:\d\d [ap]m$/);
});

test('lengths and places in the episode', () => {
  assert.equal(duration(306.94), '5 min');
  assert.equal(duration(37.5), '38 sec');
  assert.equal(counter(307.9), '5:07');
  assert.equal(counter(-1), '0:00');
  assert.equal(spoken(307), '5 minutes 7 seconds');
  assert.equal(spoken(61), '1 minute 1 second');
  assert.equal(spoken(120), '2 minutes');
  assert.equal(spoken(0), '0 seconds');
});

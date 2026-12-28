import assert from 'node:assert/strict'
import test from 'node:test'
import { parseServerDate, formatDate } from '../src/lib/time.ts'

test('server dates without a zone are interpreted as UTC', () => {
  assert.equal(parseServerDate('2026-01-02T03:04:05')?.toISOString(), '2026-01-02T03:04:05.000Z')
})

test('explicit offsets are preserved and invalid dates are rejected', () => {
  assert.equal(parseServerDate('2026-01-02T03:04:05+03:00')?.toISOString(), '2026-01-02T00:04:05.000Z')
  assert.equal(parseServerDate('invalid'), null)
  assert.equal(formatDate(null), '—')
})

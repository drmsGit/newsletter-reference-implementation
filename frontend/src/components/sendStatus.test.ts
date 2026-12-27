import { expect, it } from 'vitest'

import { duration } from './sendStatus'

it.each([
  [10, 6000, 'less than a minute'],
  [100, 6000, '1 minute'],
  [101, 6000, '2 minutes'],
  [1000, 6000, '10 minutes'],
  [9000, 6000, '1.5 hours'],
  [1_000_000, 300_000, '3.4 hours'],
])('%i mails at %i an hour take %s', (mails, perHour, words) => {
  expect(duration(mails, perHour)).toBe(words)
})

/**
 * How a send stands, in words: one wording for every screen (task-127.5,
 * ADR-213 point 1). The server's own words, `partial_failed` and the like, are
 * for programs.
 */
const WORDS: Record<string, string> = {
  draft: 'Planned',
  scheduled: 'Scheduled',
  queued: 'Waiting for its turn',
  sending: 'Sending',
  stopping: 'Stopping',
  stopped: 'Stopped',
  sent: 'Sent',
  partial_failed: 'Partly failed',
  failed: 'Failed',
  no_recipients: 'Nobody to mail',
}

export function sendStatus(status: string): string {
  return WORDS[status] ?? status.replaceAll('_', ' ')
}

/** Accepted, and not at its end: its numbers still change. */
export function isUnderWay(status: string | undefined): boolean {
  return status === 'queued' || status === 'sending' || status === 'stopping'
}

export type Counted = {
  status: string
  sent_count?: number
  failed_count?: number
  excluded_count?: number
  left_count?: number | null
  send_speed?: number | null
}

/** How many of how many are dealt with, or null when that is not a question. */
export function howFar(send: Counted): { done: number; of: number } | null {
  if (!isUnderWay(send.status) || send.left_count == null) return null
  const done = (send.sent_count ?? 0) + (send.failed_count ?? 0) + (send.excluded_count ?? 0)
  return { done, of: done + send.left_count }
}

/** How long this many mails take at this speed, in words: "10 minutes". */
export function duration(mails: number, perHour: number): string {
  const minutes = (mails * 60) / perHour
  if (minutes < 1) return 'less than a minute'
  if (minutes < 90) return Math.ceil(minutes) === 1 ? '1 minute' : `${Math.ceil(minutes)} minutes`
  const hours = Math.ceil(minutes / 6) / 10
  return `${hours.toLocaleString()} hours`
}

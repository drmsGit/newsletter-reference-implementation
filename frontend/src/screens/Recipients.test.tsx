import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Route, Routes } from 'react-router'

import Recipients, { NoRecipientOpen, RecipientsSplit } from './Recipients'
import RecipientDetail from './RecipientDetail'
import { jsonResponse, page, renderWithProviders, stubFetch } from '../test-utils'

afterEach(() => vi.unstubAllGlobals())

const ANNA = {
  id: 7, external_id: 'crm-anna', email: 'anna@example.invalid', language: 'de', status: 'active',
  email_consent_status: 'opted_in', created_at: '2026-09-01T00:00:00Z', updated_at: '2026-09-01T00:00:00Z',
  addresses: [{ channel: 'email', value: 'anna@example.invalid', status: 'active', is_primary: true }],
  consent: [],
}

const event = (event_type: string, occurred_at: string, content_title: string | null, taught: [string, number][]) => ({
  id: occurred_at, event_type, occurred_at, content_title,
  contributions: taught.map(([category_name, base_weight]) => ({ category_name, base_weight })),
})

const ACTIVITY = {
  recipient_id: 7, external_id: 'crm-anna', language: 'de', status: 'active',
  addresses: [
    { channel: 'email', value: 'anna@example.invalid', status: 'active', is_primary: true },
    { channel: 'push', value: 'long-random-token', status: 'expired', is_primary: false },
  ],
  preferences: [{ category_id: 3, category_name: 'Beach', score: 8.5 }],
  decisions: [{ id: 1, decision_slot_id: 4, content_record_id: 42, content_title: 'Lisbon in spring',
    content_version: 2, score: 9, reason: 'top_score', created_at: '2026-10-01T10:00:00Z' }],
  deliveries: [{ id: 5, send_instance_id: 11, send_instance_name: 'Spring edition', status: 'sent', channel: 'email',
    purpose: 'marketing', exclusion_reason: null, provider: 'mock', provider_message_id: 'm-1',
    sent_at: '2026-10-01T10:05:00Z', created_at: '2026-10-01T10:00:00Z', audience_group_id: 21, audience_group_name: 'Germans',
    choices: [
      { content_record_id: 42, content_title: 'Lisbon in spring', why: 'The best match of their interests.' },
      { content_record_id: 43, content_title: 'Porto', why: null },
      { content_record_id: 44, content_title: 'Madrid', why: 'The best match of their interests.' },
    ],
    events: [
      event('click', '2026-10-01T12:00:00Z', 'Lisbon in spring', [['Beach', 3]]),
      event('click', '2026-10-01T11:30:00Z', 'Lisbon in spring', [['Beach', 3], ['City', 1]]),
      event('open', '2026-10-01T11:00:00Z', null, [['Beach', 0]]),
      event('delivered', '2026-10-01T10:06:00Z', null, []),
    ] },
  { id: 6, send_instance_id: 12, send_instance_name: 'Autumn edition', status: 'excluded', channel: 'email',
    purpose: 'marketing', exclusion_reason: 'consent: withdrawn', provider: null, provider_message_id: null,
    sent_at: null, created_at: '2026-09-20T10:00:00Z', audience_group_id: null, audience_group_name: null,
    choices: [], events: [] }],
  consent_grid: [
    { channel: 'email', purpose: 'marketing', status: 'opted_in', consenting: true, source: 'crm', recorded_at: '2026-09-01T00:00:00Z' },
    { channel: 'push', purpose: 'marketing', status: null, consenting: false, source: null, recorded_at: null },
  ],
  consent_history: [{ brand_id: 1, brand_name: 'Acme', channel: 'email', purpose: 'marketing', status: 'opted_out',
    source: 'provider', reason: 'bounced', created_at: '2026-09-01T00:00:00Z' }],
}

const GROUPS = {
  email: [
    { group_id: 21, group_name: 'Germans', member: true, reasons: [{ kind: 'rule', label: 'Language de' }] },
    { group_id: 22, group_name: 'Spring sample', member: false,
      reasons: [{ kind: 'pinned', label: null }, { kind: 'excluded', label: 'Paused' }] },
  ],
  push: [
    { group_id: 21, group_name: 'Germans', member: false,
      reasons: [{ kind: 'rule', label: 'Language de' }, { kind: 'not_agreed', label: 'push' }] },
  ],
}

function server() {
  const asked: URLSearchParams[] = []
  const writes: Request[] = []
  const handlers = {
    'GET /recipients/': (request: Request) => {
      asked.push(new URL(request.url).searchParams)
      return jsonResponse(page([ANNA]))
    },
    'GET /recipients/7/activity': () => jsonResponse(ACTIVITY),
    'GET /recipients/7/audience-groups': (request: Request) => {
      const channel = new URL(request.url).searchParams.get('channel') as 'email' | 'push'
      asked.push(new URL(request.url).searchParams)
      return jsonResponse(page(GROUPS[channel]))
    },
    'GET /settings': () => jsonResponse({ channels: [{ name: 'email', available: true }, { name: 'push', available: true }] }),
  }
  const any = (request: Request) => {
    writes.push(request)
    return jsonResponse({}, 405)
  }
  return { asked, writes, handlers: { ...handlers, 'POST /recipients/': any, 'PUT /recipients/7': any } }
}

function open(route: string, handlers: Record<string, (r: Request) => Response>) {
  stubFetch(handlers as never)
  renderWithProviders(
    <Routes>
      <Route path="/recipients" element={<Recipients />} />
      <Route path="/recipients/:id" element={<RecipientDetail />} />
    </Routes>,
    { route },
  )
}

describe('the recipients list (task-292)', () => {
  it('finds a person by identifier or address on the server and opens them', async () => {
    const { handlers, asked } = server()
    open('/recipients', handlers)
    expect(await screen.findByText('crm-anna')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(/Find a recipient/), { target: { value: 'anna' } })
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    await waitFor(() => expect(asked.at(-1)?.get('q')).toBe('anna'))
    fireEvent.click(await screen.findByText('crm-anna'))
    expect(await screen.findByRole('heading', { name: 'crm-anna' })).toBeInTheDocument()
  })
})

describe('one person: why did they get this (task-292)', () => {
  const section = (name: string) => screen.findByRole('region', { name })

  it('says it is read-only, and why', async () => {
    open('/recipients/7', server().handlers)
    expect(await screen.findByText(/Read-only/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Save|Edit|Delete|Unsubscribe/ })).not.toBeInTheDocument()
  })

  it('shows this brand\'s consent per channel, a cell never asked reading as not asked', async () => {
    open('/recipients/7', server().handlers)
    const consent = await section('Consent')
    const rows = within(consent).getAllByRole('row').map((r) => r.textContent)
    expect(rows.some((r) => r?.startsWith('emailmarketingopted_in'))).toBe(true)
    expect(rows.some((r) => r?.startsWith('pushmarketingNot asked'))).toBe(true)
  })

  it('shows the audience groups per channel with the reason, as of now', async () => {
    const { handlers, asked } = server()
    open('/recipients/7', handlers)
    const groups = await section('Audience groups')
    expect(await within(groups).findByRole('link', { name: 'Germans' })).toHaveAttribute('href', '/audiences/21')
    const rows = within(groups).getAllByRole('row').map((r) => r.textContent)
    expect(rows).toContain('GermansInMatched rule “Language de”')
    expect(rows).toContain('Spring sampleOutAdded by hand · Removed by exclusion “Paused”')
    expect(within(groups).getByText(/As of now/)).toBeInTheDocument()

    fireEvent.click(within(groups).getByRole('button', { name: /email/ }))
    fireEvent.click(await screen.findByRole('option', { name: 'push' }))
    await waitFor(() => expect(asked.at(-1)?.get('channel')).toBe('push'))
    expect(await within(groups).findByText('Matched rule “Language de” · Not agreed to push')).toBeInTheDocument()
  })

  it('says who they are: an email as it is, a device without its token', async () => {
    open('/recipients/7', server().handlers)
    expect(await screen.findByText('anna@example.invalid')).toBeInTheDocument()
    expect(screen.getByText(/A device for push/)).toHaveTextContent('A device for push · expired, not used')
    expect(screen.queryByText(/long-random-token/)).not.toBeInTheDocument()
    expect(screen.getByText('de')).toBeInTheDocument()
    expect(screen.getByText('active')).toBeInTheDocument()
  })

  it('explains a mail: the audience, what was chosen and why, what they did and what it raised', async () => {
    open('/recipients/7', server().handlers)
    const mail = await screen.findByRole('article', { name: 'Spring edition' })
    expect(within(mail).getByRole('link', { name: 'Spring edition' })).toHaveAttribute('href', '/deliveries/11')
    expect(within(mail).getByRole('link', { name: 'Germans' })).toHaveAttribute('href', '/audiences/21')
    expect(within(mail).getByRole('link', { name: 'Lisbon in spring' })).toHaveAttribute('href', '/content/42')
    const lines = [...mail.querySelectorAll('p')].map((p) => p.textContent ?? '')
    expect(lines).toContain('Chosen for them: Lisbon in spring · MadridThe best match of their interests.')
    expect(lines).toContain('Chosen for them: Porto')
    const did = lines.slice(-3)
    expect(did[0]).toMatch(/^Delivered · /)
    expect(did[1]).toMatch(/^Opened · /)
    expect(did[1]).not.toMatch(/raised/)
    expect(did[2]).toMatch(/^Clicked “Lisbon in spring” 2 times · .* · raised their interest in Beach, City$/)
  })

  it('says why a mail was not sent, and warns that an open can be the program', async () => {
    open('/recipients/7', server().handlers)
    const mail = await screen.findByRole('article', { name: 'Autumn edition' })
    expect(mail).toHaveTextContent(/Not sent · email · .*because: consent: withdrawn/)
    expect(mail).not.toHaveTextContent(/Through the audience|Chosen for them/)
    expect(screen.getByText(/can also be a mail program/)).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Decisions' })).not.toBeInTheDocument()
  })

  it('shows their interests, and why they opted out', async () => {
    open('/recipients/7', server().handlers)
    expect(within(await section('Interests')).getByText('Beach')).toBeInTheDocument()
    const history = await section('Consent history')
    expect(within(history).getByText('Acme')).toBeInTheDocument()
    expect(within(history).getByText('Address bounced')).toBeInTheDocument()
  })
})

describe("the recipient page's tables (task-392 item 17)", () => {
  const section = (name: string) => screen.findByRole('region', { name })
  it.each(['Consent', 'Audience groups', 'Interests', 'Consent history'])(
    '%s is a named table with column headers, each row named by its first cell',
    async (title) => {
      open('/recipients/7', server().handlers)
      const card = await section(title)
      const table = await within(card).findByRole('table', { name: title })
      expect(within(table).getAllByRole('columnheader').length).toBeGreaterThan(1)
      const [, ...body] = within(table).getAllByRole('row')
      expect(body.length).toBeGreaterThan(0)
      for (const row of body) expect(within(row).getAllByRole('rowheader')).toHaveLength(1)
    },
  )
})

describe('the people beside the open one (task-372)', () => {
  it("opens another person with the list's search and page, not the open person's channel", async () => {
    const BEN = { ...ANNA, id: 8, external_id: 'crm-ben' }
    const { handlers, asked } = server()
    stubFetch({
      ...handlers,
      'GET /recipients/': (request: Request) => {
        asked.push(new URL(request.url).searchParams)
        return jsonResponse(page([ANNA, BEN]))
      },
      'GET /recipients/8/activity': () => jsonResponse({ ...ACTIVITY, recipient_id: 8, external_id: 'crm-ben' }),
      'GET /recipients/8/audience-groups': (request: Request) => {
        asked.push(new URL(request.url).searchParams)
        return jsonResponse(page([]))
      },
    } as never)
    renderWithProviders(
      <Routes>
        <Route element={<RecipientsSplit />}>
          <Route path="/recipients" element={<NoRecipientOpen />} />
          <Route path="/recipients/:id" element={<RecipientDetail />} />
        </Route>
      </Routes>,
      { route: '/recipients/7?q=crm&offset=50&channel=push' },
    )
    await screen.findByRole('heading', { name: 'crm-anna', level: 2 })
    fireEvent.click(await screen.findByText('crm-ben'))
    await screen.findByRole('heading', { name: 'crm-ben', level: 2 })
    const row = within(screen.getByRole('grid', { name: 'Recipients' })).getByRole('row', { name: /crm-ben/ })
    expect(row).toHaveAttribute('aria-selected', 'true')
    // The list kept its search and page throughout; the new person starts on the first channel.
    const lists = asked.filter((p) => !p.has('channel'))
    expect(lists.length).toBeGreaterThan(0)
    expect(lists.every((p) => p.get('q') === 'crm' && p.get('offset') === '50')).toBe(true)
    await waitFor(() => expect(asked.at(-1)?.get('channel')).toBe('email'))
  })
})

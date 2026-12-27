import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Route, Routes, useLocation } from 'react-router'

import ApprovalDetail from './ApprovalDetail'
import Approvals, { ApprovalsSplit, NoRequestOpen } from './Approvals'
import { jsonResponse, page, renderWithProviders, stubFetch } from '../test-utils'

afterEach(() => vi.unstubAllGlobals())

const A_ROW = {
  id: 7,
  action_key: 'ai_subject_apply',
  label: 'Apply a suggested subject',
  summary: 'Variant 3 of Spring launch',
  status: 'pending',
  brand_id: 1,
  requested_by_type: 'integration',
  requested_by_id: 2,
  created_at: '2026-09-20T10:00:00Z',
  expires_at: '2026-09-21T10:00:00Z',
  decided_at: null,
}

describe('the approval inbox', () => {
  it('shows who requested each item, as the server typed it', async () => {
    /**
     * ADR-166 point 3 made "a person" and "an integration" durably different
     * actors. An inbox that rendered both as "someone" would discard the fact
     * that explains why a request exists at all.
     */
    stubFetch({ 'GET /approvals/': () => jsonResponse(page([A_ROW])) })
    renderWithProviders(<Approvals />)

    expect(await screen.findByText('Apply a suggested subject')).toBeInTheDocument()
    expect(screen.getByText('integration')).toBeInTheDocument()
  })
})

describe('a request whose action type has no deadline (task-210)', () => {
  /** ADR-142 §4's addendum: it never expires, and the screens say so rather than showing a blank. */
  it('says No deadline in the inbox and in the detail', async () => {
    const ageless = { ...A_ROW, expires_at: null }
    stubFetch({
      'GET /approvals/': () => jsonResponse(page([ageless])),
      'GET /approvals/7': () => jsonResponse({ ...ageless, payload: {}, rows: [], may_decide: true, blocked_reason: null,
        describe_error: null, warnings: [], options: null }),
    })
    renderWithProviders(
      <Routes>
        <Route path="/approvals" element={<Approvals />} />
        <Route path="/approvals/:id" element={<ApprovalDetail />} />
      </Routes>,
      { route: '/approvals' },
    )
    const row = (await screen.findByText('Apply a suggested subject')).closest('[role="row"]') as HTMLElement
    expect(within(row).getByText('No deadline')).toBeInTheDocument()
    fireEvent.click(within(row).getByText('Apply a suggested subject'))
    expect(await screen.findByText('No deadline')).toBeInTheDocument()
  })
})

describe('an approval in detail', () => {
  it('reads may_decide from the server rather than deciding for itself', async () => {
    /**
     * **The assertion that keeps a rule on the server.**
     *
     * `docs/react-screen-inventory.md` lists "deciding whether a person may
     * approve a particular held action" among the things the SPA must never
     * reimplement: the real check is against the ROW's brand, not the reader's.
     * A client that computed it would be a second answer free to disagree.
     */
    stubFetch({
      'GET /approvals/7': () =>
        jsonResponse({
          ...A_ROW,
          rows: [{ label: 'Variant', value: 'Spring launch / 3' }],
          may_decide: false,
          blocked_reason: 'You requested this yourself.',
          warnings: [],
          options: null,
        }),
    })

    renderWithProviders(
      <Routes>
        <Route path="/approvals/:id" element={<ApprovalDetail />} />
      </Routes>,
      { route: '/approvals/7' },
    )

    expect(await screen.findByRole('status')).toHaveTextContent(/cannot decide this request/i)
    expect(screen.getByText('You requested this yourself.', { exact: false })).toBeInTheDocument()
    // The server's own description of the request, rendered generically.
    expect(screen.getByText('Spring launch / 3')).toBeInTheDocument()
  })
})

describe('narrowing and paging the inbox', () => {
  const OPTIONS = {
    actions: [{ key: 'send.fire', label: 'Fire a send' }],
    requesters: [
      { type: 'integration', id: 5, name: 'Acme Agency' },
      { type: 'user', id: 1, name: 'Sam Planner' },
    ],
  }

  function lastListQuery(fetchMock: ReturnType<typeof stubFetch>) {
    const calls = fetchMock.mock.calls
      .map(([input]) => new URL((input as Request).url))
      .filter((u) => u.pathname === '/approvals/')
    return calls[calls.length - 1].searchParams
  }

  it('names each requester as the server names them, with their kind', async () => {
    stubFetch({
      'GET /approvals/': () =>
        jsonResponse(page([{ ...A_ROW, requested_by_id: 5, requested_by_name: 'Acme Agency' }])),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(<Approvals />)
    const table = await screen.findByRole('grid', { name: 'Waiting for a decision' })
    expect(await within(table).findByText('Acme Agency (integration)')).toBeInTheDocument()
  })

  it('says before anyone decides that a requester is no longer allowed (task-331)', async () => {
    stubFetch({
      'GET /approvals/': () =>
        jsonResponse(page([
          { ...A_ROW, requested_by_name: 'Acme Agency', requester_allowed: false },
          { ...A_ROW, id: 8, requested_by_name: 'n8n', requester_allowed: true },
        ])),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(<Approvals />)
    const table = await screen.findByRole('grid', { name: 'Waiting for a decision' })
    expect(await within(table).findAllByText(/no longer allowed; approving withdraws it/)).toHaveLength(1)
  })

  it('sends the filters held in the URL, so a narrowed inbox can be linked to', async () => {
    const fetchMock = stubFetch({
      'GET /approvals/': () => jsonResponse(page([])),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(
      <Routes>
        <Route path="/approvals" element={<Approvals />} />
      </Routes>,
      { route: '/approvals?action=send.fire&requester=integration:5' },
    )
    expect(await screen.findByText('No request matches these filters.')).toBeInTheDocument()
    const sent = lastListQuery(fetchMock)
    // The inbox holds only what is waiting (Q1.6); no status is chosen here.
    expect(sent.get('status')).toBe('pending')
    expect(sent.get('action_key')).toBe('send.fire')
    expect(sent.get('requested_by_type')).toBe('integration')
    expect(sent.get('requested_by_id')).toBe('5')
    expect(sent.get('limit')).toBe('50')
  })

  it('pages older from a full page, and a new filter starts from the first page', async () => {
    const full = Array.from({ length: 50 }, (_, i) => ({ ...A_ROW, id: 1000 + i }))
    const fetchMock = stubFetch({
      // 120 in total: three pages. The server's total drives the pager (ADR-185).
      'GET /approvals/': (request) =>
        jsonResponse(page(full, {
          total: 120,
          offset: Number(new URL(request.url).searchParams.get('offset') ?? 0),
        })),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(
      <Routes>
        <Route path="/approvals" element={<Approvals />} />
      </Routes>,
      { route: '/approvals' },
    )
    expect(await screen.findByText('1–50 of 120')).toBeInTheDocument()
    fireEvent.click(await screen.findByRole('button', { name: 'Older' }))
    await waitFor(() => expect(lastListQuery(fetchMock).get('offset')).toBe('50'))
    expect(screen.getByRole('button', { name: 'Newer' })).not.toBeDisabled()

    // Choosing a requester resets the page.
    fireEvent.click(screen.getByRole('button', { name: /Requested by/ }))
    fireEvent.click(await screen.findByRole('option', { name: 'Acme Agency (integration)' }))
    await waitFor(() => expect(lastListQuery(fetchMock).get('requested_by_id')).toBe('5'))
    expect(lastListQuery(fetchMock).get('offset')).toBe('0')
  })
})


describe('deciding a request', () => {
  const PENDING = {
    ...A_ROW,
    status: 'pending',
    rows: [{ label: 'Send', value: 'Spring launch' }],
    may_decide: true,
    blocked_reason: null,
    describe_error: null,
    warnings: [] as string[],
    options: null as null | { index: number; label: string }[],
  }

  function renderDetail() {
    return renderWithProviders(
      <Routes>
        <Route path="/approvals/:id" element={<ApprovalDetail />} />
      </Routes>,
      { route: '/approvals/7' },
    )
  }

  function bodies(fetchMock: ReturnType<typeof stubFetch>, path: string) {
    return Promise.all(
      fetchMock.mock.calls
        .map(([input]) => input as Request)
        .filter((r) => r.method === 'POST' && new URL(r.url).pathname === path)
        .map((r) => r.clone().json()),
    )
  }

  it('an approved send links to where it stands (task-127.5)', async () => {
    stubFetch({
      'GET /approvals/7': () => jsonResponse({
        ...PENDING, status: 'approved', subject_type: 'send_instance', subject_id: 41,
        outcome: 'Accepted: the send is waiting for its turn.',
      }),
    })
    renderDetail()
    const link = await screen.findByRole('link', { name: 'Accepted: the send is waiting for its turn.' })
    expect(link).toHaveAttribute('href', '/deliveries/41')
  })

  it('approves in one press, says what happened, and re-reads the request', async () => {
    let reads = 0
    const fetchMock = stubFetch({
      'GET /approvals/7': () => {
        reads += 1
        return jsonResponse(PENDING)
      },
      'POST /approvals/7/approve': () =>
        jsonResponse({ ok: true, message: 'Approved and executed.', status: 'approved' }),
    })
    renderDetail()

    fireEvent.click(await screen.findByRole('button', { name: 'Approve and run' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Approved and executed.')
    // No reason typed: sent as nothing, never as an empty string to store.
    expect(await bodies(fetchMock, '/approvals/7/approve')).toEqual([
      { reason: null, choice_index: null },
    ])
    await waitFor(() => expect(reads).toBe(2))
  })

  it('rejects with the reason the person typed', async () => {
    const fetchMock = stubFetch({
      'GET /approvals/7': () => jsonResponse(PENDING),
      'POST /approvals/7/reject': () =>
        jsonResponse({ ok: true, message: 'Rejected.', status: 'rejected' }),
    })
    renderDetail()

    fireEvent.change(await screen.findByLabelText(/Reason/), {
      target: { value: '  Wrong audience  ' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Reject' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Rejected.')
    expect(await bodies(fetchMock, '/approvals/7/reject')).toEqual([
      { reason: 'Wrong audience', choice_index: null },
    ])
  })

  it('needs an option chosen before a pick-one can be approved, and sends its index', async () => {
    const fetchMock = stubFetch({
      'GET /approvals/7': () =>
        jsonResponse({
          ...PENDING,
          options: [
            { index: 0, label: 'Spring is here' },
            { index: 1, label: 'Go now' },
          ],
        }),
      'POST /approvals/7/approve': () =>
        jsonResponse({ ok: true, message: 'Approved and executed.', status: 'approved' }),
    })
    renderDetail()

    const approve = await screen.findByRole('button', { name: 'Approve and run' })
    expect(approve).toBeDisabled()
    fireEvent.click(screen.getByRole('radio', { name: 'Go now' }))
    expect(approve).not.toBeDisabled()
    fireEvent.click(approve)
    await screen.findByRole('status')
    expect(await bodies(fetchMock, '/approvals/7/approve')).toEqual([
      { reason: null, choice_index: 1 },
    ])
  })

  it('can still reject what the action says it cannot run, but never approve it', async () => {
    stubFetch({
      'GET /approvals/7': () =>
        jsonResponse({ ...PENDING, blocked_reason: 'The send was already fired.' }),
    })
    renderDetail()
    expect(await screen.findByRole('button', { name: 'Approve and run' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Reject' })).not.toBeDisabled()
  })

  it('warns on the detail that approving will withdraw it (task-331)', async () => {
    stubFetch({ 'GET /approvals/7': () => jsonResponse({ ...PENDING, requester_allowed: false }) })
    renderDetail()
    expect(await screen.findByText(/Approving will withdraw the request, and nothing will run/))
      .toBeInTheDocument()
  })

  it('does not warn while the requester is still allowed', async () => {
    stubFetch({ 'GET /approvals/7': () => jsonResponse({ ...PENDING, requester_allowed: true }) })
    renderDetail()
    await screen.findByRole('button', { name: 'Reject' })
    expect(screen.queryByText(/Approving will withdraw/)).not.toBeInTheDocument()
  })

  it('shows the warnings, and offers no decision once a request is decided', async () => {
    stubFetch({
      'GET /approvals/7': () =>
        jsonResponse({
          ...PENDING,
          status: 'rejected',
          warnings: ['The audience changed since this was requested.'],
          decision_reason: 'Wrong audience',
        }),
    })
    renderDetail()
    expect(await screen.findByText('The audience changed since this was requested.'))
      .toBeInTheDocument()
    expect(screen.getByText('Wrong audience')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Reject' })).not.toBeInTheDocument()
  })
})


describe('the decision history', () => {
  const OPTIONS = { actions: [], requesters: [] }

  function lastQuery(fetchMock: ReturnType<typeof stubFetch>) {
    const calls = fetchMock.mock.calls
      .map(([input]) => new URL((input as Request).url))
      .filter((u) => u.pathname === '/approvals/')
    return calls[calls.length - 1].searchParams
  }

  it('lists what was decided, who decided it and why, apart from the inbox', async () => {
    /** Manager Workflow Q1.6: log and queue stay separate. */
    const fetchMock = stubFetch({
      'GET /approvals/': () =>
        jsonResponse(page([
          { ...A_ROW, id: 1, status: 'rejected', decided_at: '2026-10-01T10:00:00Z',
            decided_by_type: 'user', decided_by_id: 3, decided_by_name: 'Robin Approver',
            decision_reason: 'Wrong audience' },
          { ...A_ROW, id: 2, status: 'expired', decided_at: null, decided_by_name: null },
        ])),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(<Approvals mode="history" />)

    const table = await screen.findByRole('grid', { name: 'Decided requests' })
    expect(within(table).getByText('Robin Approver')).toBeInTheDocument()
    expect(within(table).getByText('Wrong audience')).toBeInTheDocument()
    expect(within(table).getByText('nobody (expired)')).toBeInTheDocument()
    // The outcome as the request page's status chip (task-372): a glyph and a word.
    expect(within(table).getByText('Rejected')).toHaveClass('chip')
    expect(lastQuery(fetchMock).get('status')).toBe('decided')
    expect(screen.getByRole('link', { name: /Waiting for a decision/ })).toHaveAttribute(
      'href', '/approvals')
  })

  it('says what an approved send ended in, linked to the send (task-338)', async () => {
    stubFetch({
      'GET /approvals/': () =>
        jsonResponse(page([
          { ...A_ROW, id: 3, status: 'approved', decided_at: '2026-10-02T10:00:00Z', subject_type: 'send_instance',
            subject_id: 41, outcome: 'Partly failed: 940 delivered, 60 failed, 0 excluded.' },
        ])),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(<Approvals mode="history" />)
    const table = await screen.findByRole('grid', { name: 'Decided requests' })
    const link = await within(table).findByRole('link', { name: 'Partly failed: 940 delivered, 60 failed, 0 excluded.' })
    expect(link).toHaveAttribute('href', '/deliveries/41')
  })

  it('the inbox offers no status choice and links to the history instead', async () => {
    stubFetch({
      'GET /approvals/': () => jsonResponse(page([])),
      'GET /approvals/filter-options': () => jsonResponse(OPTIONS),
    })
    renderWithProviders(<Approvals />)
    expect(await screen.findByText('Nothing is waiting for a decision.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Status/ })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Decision history/ })).toHaveAttribute(
      'href', '/approvals/history')
  })
})


describe('the pager', () => {
  it('disables Older exactly on the last page, because it knows the total', async () => {
    /** Before ADR-185 a full last page led to an empty one; the total ends that. */
    const last = Array.from({ length: 20 }, (_, i) => ({ ...A_ROW, id: 2000 + i }))
    stubFetch({
      'GET /approvals/': () => jsonResponse(page(last, { total: 120, offset: 100 })),
      'GET /approvals/filter-options': () => jsonResponse({ actions: [], requesters: [] }),
    })
    renderWithProviders(
      <Routes>
        <Route path="/approvals" element={<Approvals />} />
      </Routes>,
      { route: '/approvals?offset=100' },
    )
    expect(await screen.findByText('101–120 of 120')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Older' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Newer' })).not.toBeDisabled()
  })
})

describe('the inbox beside the open request (task-372)', () => {
  function Where() {
    const location = useLocation()
    return <p data-testid="where">{location.pathname + location.search}</p>
  }

  it('keeps the filters when a request opens, and marks the open row for assistive technology', async () => {
    stubFetch({
      'GET /approvals/': () => jsonResponse(page([A_ROW, { ...A_ROW, id: 8, label: 'Fire a send' }])),
      'GET /approvals/filter-options': () => jsonResponse({ actions: [], requesters: [] }),
      'GET /approvals/7': () => jsonResponse({ ...A_ROW, payload: {}, rows: [], may_decide: false, blocked_reason: null,
        describe_error: null, warnings: [], options: null }),
    })
    renderWithProviders(
      <>
        <Routes>
          <Route element={<ApprovalsSplit />}>
            <Route path="/approvals" element={<NoRequestOpen />} />
            <Route path="/approvals/:id" element={<ApprovalDetail />} />
          </Route>
        </Routes>
        <Where />
      </>,
      { route: '/approvals?action=ai_subject_apply' },
    )
    expect(await screen.findByText('Select a request to review it.')).toBeInTheDocument()
    const row = (await screen.findByText('Apply a suggested subject')).closest('[role="row"]') as HTMLElement
    fireEvent.click(within(row).getByText('Apply a suggested subject'))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/approvals/7?action=ai_subject_apply'))
    await waitFor(() => expect(row).toHaveAttribute('aria-selected', 'true'))
    // Pressing the open row again keeps it open.
    fireEvent.click(within(row).getByText('Apply a suggested subject'))
    expect(screen.getByTestId('where')).toHaveTextContent('/approvals/7?action=ai_subject_apply')
    expect(row).toHaveAttribute('aria-selected', 'true')
  })
})

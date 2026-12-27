import { fireEvent, screen } from '@testing-library/react'
import { Link, Route, Routes } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'

import { jsonResponse, page, renderWithProviders, stubFetch } from '../test-utils'
import DeliveryDetail from './DeliveryDetail'

afterEach(() => vi.unstubAllGlobals())

function delivery(id: number, name: string) {
  return jsonResponse({
    id, name, status: 'sent', execution_count: 1, sent_count: 1, failed_count: 0,
    excluded_count: 0, exclusions_by_stage: {},
  })
}

function recipients(sendId: number, recipient: string) {
  return page([{
    id: sendId * 10, send_instance_id: sendId, recipient_id: sendId * 100,
    recipient_external_id: recipient, status: 'sent',
  }])
}

it('does not show the previous send’s recipients while the selected send loads its own', async () => {
  let completeRecipients!: () => void
  const released = new Promise<void>((resolve) => {
    completeRecipients = resolve
  })
  const fetchMock = stubFetch({
    'GET /delivery/send-instances/4': () => delivery(4, 'First send'),
    'GET /delivery/send-instances/4/executions': () => jsonResponse(recipients(4, 'first-recipient')),
    'GET /delivery/send-instances/5': () => delivery(5, 'Second send'),
  })
  const respond = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (input) => {
    if (typeof input !== 'string' && input.method === 'GET' &&
        new URL(input.url).pathname === '/delivery/send-instances/5/executions') {
      await released
      return jsonResponse(recipients(5, 'second-recipient'))
    }
    return respond(input)
  })
  renderWithProviders(
    <>
      <Link to="/deliveries/5">Open second send</Link>
      <Routes>
        <Route path="/deliveries/:id" element={<DeliveryDetail />} />
      </Routes>
    </>,
    { route: '/deliveries/4' },
  )

  try {
    expect(await screen.findByText('first-recipient')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('link', { name: 'Open second send' }))
    expect(await screen.findByRole('heading', { name: 'Second send' })).toBeInTheDocument()
    expect(screen.queryByText('first-recipient')).not.toBeInTheDocument()
  } finally {
    completeRecipients()
  }
  expect(await screen.findByText('second-recipient')).toBeInTheDocument()
})

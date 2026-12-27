import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'

import { jsonResponse, page, renderWithProviders, stubFetch } from '../test-utils'
import RecipientDetail from './RecipientDetail'

afterEach(() => vi.unstubAllGlobals())

function click(id: number, contentId: number, category: string, at: string) {
  return {
    id,
    event_type: 'click',
    occurred_at: at,
    content_title: 'Spring walks',
    event_data: { content_record_id: contentId },
    contributions: [{ category_name: category, base_weight: 1 }],
  }
}

it('keeps click signals separate for different articles with the same title', async () => {
  stubFetch({
    'GET /settings': () => jsonResponse({ channels: [{ name: 'email', available: true }] }),
    'GET /recipients/7/audience-groups': () => jsonResponse(page([])),
    'GET /recipients/7/activity': () => jsonResponse({
      recipient_id: 7,
      external_id: 'reader',
      status: 'active',
      addresses: [],
      preferences: [],
      consent_grid: [],
      consent_history: [],
      deliveries: [{
        id: 11,
        send_instance_id: 1,
        send_instance_name: 'Newsletter',
        channel: 'email',
        status: 'sent',
        created_at: '2026-12-27T09:00:00Z',
        choices: [],
        events: [
          click(2, 42, 'Coast', '2026-12-27T11:00:00Z'),
          click(1, 21, 'Mountains', '2026-12-27T10:00:00Z'),
        ],
      }],
    }),
  })

  renderWithProviders(
    <Routes>
      <Route path="/recipients/:id" element={<RecipientDetail />} />
    </Routes>,
    { route: '/recipients/7' },
  )

  const mail = await screen.findByRole('article', { name: 'Newsletter' })
  const clickLines = [...mail.querySelectorAll('p')]
    .map((row) => row.textContent ?? '')
    .filter((line) => line.startsWith('Clicked'))
  expect(clickLines).toHaveLength(2)
  expect(clickLines[0]).toMatch(/raised their interest in Mountains$/)
  expect(clickLines[1]).toMatch(/raised their interest in Coast$/)
})

import { screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { Route, Routes } from 'react-router'

import IntegrationDetail from './IntegrationDetail'
import { A_SESSION, jsonResponse, renderWithProviders, stubFetch } from '../test-utils'

afterEach(() => vi.unstubAllGlobals())

const DAY = 86_400_000
const at = (days: number) => new Date(Date.now() + days * DAY).toISOString()
const key = (id: number, name: string, extra: object) => ({
  id, key_id: name, label: null, created_at: at(-400), last_used_at: null, revoked_at: null, expires_at: null,
  expiring_soon: false, ...extra,
})

function open(credentials: object[]) {
  stubFetch({
    'GET /auth/session': () => jsonResponse(A_SESSION),
    'GET /integrations/permissions': () => jsonResponse([]),
    'GET /integrations': () => jsonResponse([{
      id: 5, name: 'Test CRM', description: null, is_active: true, unattended_ceiling: 0, created_at: at(-400),
      created_by_user_id: 1, live_keys: 1, expiring_soon: false, suggested_expiry_days: null, grants: [], credentials,
    }]),
    'GET /auth/permissions': () => jsonResponse([]),
    'GET /auth/brands': () => jsonResponse([{ id: 1, key: 'test', name: 'Test', created_at: at(-400) }]),
  })
  renderWithProviders(
    <Routes>
      <Route path="/settings/integrations/:id" element={<IntegrationDetail />} />
    </Routes>,
    { route: '/settings/integrations/5' },
  )
}

it('lists an expired key apart from the live ones (ADR-166; task-440)', async () => {
  open([key(1, 'key-live', { expires_at: at(10) }), key(2, 'key-never', {}),
    key(3, 'key-expired', { expires_at: at(-1) }), key(4, 'key-revoked', { revoked_at: at(-1), expires_at: at(-1) })])
  const live = await screen.findByRole('list', { name: 'Live keys' })
  expect(live).toHaveTextContent('key-live')
  expect(live).toHaveTextContent('key-never')
  expect(live).not.toHaveTextContent('key-expired')
  const expired = screen.getByRole('list', { name: 'Expired keys' })
  expect(expired).toHaveTextContent(/key-expired.*expired/)
  expect(within(expired).queryByRole('button')).not.toBeInTheDocument()
  expect(screen.queryByText('key-revoked')).not.toBeInTheDocument()
})

it('says that nothing can call the platform when the only key has expired', async () => {
  open([key(3, 'key-expired', { expires_at: at(-1) })])
  expect(await screen.findByText('No live key: it cannot call the platform.')).toBeInTheDocument()
  expect(screen.queryByRole('list', { name: 'Live keys' })).not.toBeInTheDocument()
})

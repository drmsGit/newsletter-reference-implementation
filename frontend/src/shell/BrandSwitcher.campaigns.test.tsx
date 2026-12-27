import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { useCampaigns } from '../api/resources'
import { useSession } from '../api/session'
import { A_SESSION, jsonResponse, page, renderWithProviders, stubFetch } from '../test-utils'
import BrandSwitcher from './BrandSwitcher'

afterEach(() => vi.unstubAllGlobals())

function CampaignsInSession() {
  const session = useSession()
  const campaigns = useCampaigns()
  return (
    <>
      {session.data && <BrandSwitcher session={session.data} />}
      <ul>{campaigns.data?.items.map((campaign) => <li key={campaign.id}>{campaign.name}</li>)}</ul>
    </>
  )
}

it('hides the prior brand’s campaigns while the selected brand loads its list', async () => {
  let loadBeta!: () => void
  const betaReady = new Promise<void>((resolve) => {
    loadBeta = resolve
  })
  let switched = false
  const fetchMock = stubFetch({
    'GET /auth/session': () => jsonResponse(switched
      ? { ...A_SESSION, brand: { ...A_SESSION.brand, id: 2, key: 'beta', name: 'Beta' } }
      : A_SESSION),
    'POST /auth/session/brand': () => {
      switched = true
      return new Response(null, { status: 204 })
    },
    'GET /campaigns/': () => jsonResponse(page([{ id: 1, name: 'Acme spring campaign' }])),
  })
  const respond = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (input) => {
    if (switched && typeof input !== 'string' && input.method === 'GET' &&
        new URL(input.url).pathname === '/campaigns/') {
      await betaReady
      return jsonResponse(page([{ id: 2, name: 'Beta summer campaign' }]))
    }
    return respond(input)
  })

  renderWithProviders(<CampaignsInSession />, { route: '/campaigns' })
  try {
    expect(await screen.findByText('Acme spring campaign')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button'))
    fireEvent.click(await screen.findByRole('option', { name: 'Beta' }))
    expect(await screen.findByRole('button', { name: /Beta/ })).toBeInTheDocument()
    expect(screen.queryByText('Acme spring campaign')).not.toBeInTheDocument()
  } finally {
    loadBeta()
  }
  expect(await screen.findByText('Beta summer campaign')).toBeInTheDocument()
})

import { fireEvent, screen, waitFor } from '@testing-library/react'
import { useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import BrandSwitcher from './BrandSwitcher'
import { A_SESSION, renderWithProviders, stubFetch } from '../test-utils'

afterEach(() => vi.unstubAllGlobals())

function Where() {
  return <p data-testid="where">{useLocation().pathname}</p>
}

describe('the brand switcher', () => {
  it('is absent entirely when the session is not switchable', () => {
    /**
     * ADR-150 point 4 promises a single-brand company "never has to think about
     * the switcher". Hidden rather than disabled, because a disabled control is
     * still a control somebody has to read and dismiss.
     */
    const oneBrand = {
      ...A_SESSION,
      brand: { ...A_SESSION.brand, switchable: false },
      brands: [{ id: 1, name: 'Acme' }],
    }

    renderWithProviders(<BrandSwitcher session={oneBrand} />)

    expect(screen.queryByLabelText('Brand')).not.toBeInTheDocument()
  })

  it('offers the brands the person may switch to', () => {
    renderWithProviders(<BrandSwitcher session={A_SESSION} />)

    expect(screen.getByLabelText('Brand')).toBeInTheDocument()
    expect(screen.getByRole('button')).toHaveTextContent('Acme')
  })

  /**
   * The open row belongs to the brand just left, so it would answer "not
   * found" (task-36, lost with the move to this client; task-440). A person
   * and a category belong to no brand and stay open.
   */
  it.each([
    ['/campaigns/7', '/campaigns'],
    ['/campaigns/7/variants/3/send', '/campaigns'],
    ['/content/7', '/content/records'],
    ['/audiences/7', '/audiences'],
    ['/deliveries/7/executions/9', '/deliveries'],
    ['/decision-slots/7', '/decision-slots'],
    ['/approvals/7', '/approvals'],
    ['/settings/brand-profiles/7', '/settings/brand-profiles'],
    ['/settings/personalisation/7', '/settings/personalisation'],
    ['/approvals/history', '/approvals/history'],
    ['/content/categories/7', '/content/categories/7'],
    ['/content/graph', '/content/graph'],
    ['/recipients/7', '/recipients/7'],
    ['/monitoring', '/monitoring'],
  ])('after a switch on %s it shows %s', async (from, to) => {
    const switched = vi.fn(() => new Response(null, { status: 204 }))
    stubFetch({ 'POST /auth/session/brand': switched })
    renderWithProviders(<><BrandSwitcher session={A_SESSION} /><Where /></>, { route: from })
    fireEvent.click(screen.getByRole('button'))
    fireEvent.click(await screen.findByRole('option', { name: 'Beta' }))
    await waitFor(() => expect(switched).toHaveBeenCalled())
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent(new RegExp(`^${to}$`)))
  })

  it('stays where it is when the switch fails', async () => {
    const refused = vi.fn(() => new Response(null, { status: 500 }))
    stubFetch({ 'POST /auth/session/brand': refused })
    renderWithProviders(<><BrandSwitcher session={A_SESSION} /><Where /></>, { route: '/campaigns/7' })
    fireEvent.click(screen.getByRole('button'))
    fireEvent.click(await screen.findByRole('option', { name: 'Beta' }))
    await waitFor(() => expect(refused).toHaveBeenCalled())
    expect(screen.getByTestId('where')).toHaveTextContent('/campaigns/7')
  })
})

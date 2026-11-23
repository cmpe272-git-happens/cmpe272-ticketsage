import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../../config'
import { renderApp } from '../../test/renderApp'
import { server } from '../../test/server'

async function aiPanel() {
  return within(await screen.findByRole('region', { name: 'AI triage' }))
}

function detail(label: string) {
  return within(screen.getByRole('region', { name: 'Details' })).getByText(label).parentElement!
}

describe('AIPanel', () => {
  it('shows the classification and cited fix, and applies it on accept', async () => {
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'agent' })
    const panel = await aiPanel()

    expect(await panel.findByText('Laptop & devices')).toBeInTheDocument()
    expect(panel.getByText('Critical')).toBeInTheDocument()
    expect(panel.getByText('Service Desk')).toBeInTheDocument()
    expect(panel.getByText('88%')).toBeInTheDocument()
    expect(panel.getByRole('list', { name: 'Sources' })).toHaveTextContent("KB-0043 Laptop won't turn on or charge › Fix")

    await user.click(panel.getByRole('button', { name: 'Accept suggestion' }))

    expect((await panel.findByText('Accepted')).closest('p')).toHaveTextContent('Accepted by you')
    expect(panel.queryByRole('button', { name: 'Accept suggestion' })).not.toBeInTheDocument()
    expect(detail('Category')).toHaveTextContent('Laptop & devices')
    expect(detail('Support group')).toHaveTextContent('Service Desk')
  })

  it("applies the agent's own values on override", async () => {
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'agent' })
    const panel = await aiPanel()

    await user.click(await panel.findByRole('button', { name: 'Override' }))
    const form = within(panel.getByRole('form', { name: 'Override AI suggestion' }))
    await user.selectOptions(form.getByLabelText('Category'), 'software')
    await user.selectOptions(form.getByLabelText('Priority'), 'high')
    await user.selectOptions(form.getByLabelText('Support group'), 'Cloud')
    await user.type(form.getByLabelText('Why are you overriding? (optional)'), 'Broken VDI image, not hardware.')
    await user.click(form.getByRole('button', { name: 'Apply override' }))

    expect((await panel.findByText('Overridden')).closest('p')).toHaveTextContent('Overridden by you')
    expect(detail('Category')).toHaveTextContent('Software & apps')
    expect(detail('Support group')).toHaveTextContent('Cloud')
  })

  it('warns when the suggestion needs review', async () => {
    renderApp({ route: '/tickets/5', signedInAs: 'agent' })
    const panel = await aiPanel()

    expect((await panel.findByText('Needs review.')).parentElement).toHaveTextContent(
      'No matching knowledge-base article was found',
    )
    expect(panel.getByRole('button', { name: 'Accept suggestion' })).toBeInTheDocument()
  })

  it('says so when the AI failed', async () => {
    renderApp({ route: '/tickets/7', signedInAs: 'agent' })
    const panel = await aiPanel()

    expect(await panel.findByText(/AI suggestion unavailable/)).toBeInTheDocument()
    expect(panel.queryByRole('button', { name: 'Accept suggestion' })).not.toBeInTheDocument()
  })

  it('shows progress while the AI is still working', async () => {
    server.use(
      http.get(`${API_BASE_URL}/tickets/:id/ai-suggestion`, () =>
        HttpResponse.json({
          id: 99,
          ticket_id: 4,
          status: 'pending',
          status_reason: null,
          classification: null,
          resolution: null,
          model: null,
          prompt_version: null,
          created_at: new Date().toISOString(),
          decision: null,
          decided_by: null,
          decided_at: null,
        }),
      ),
    )
    renderApp({ route: '/tickets/4', signedInAs: 'agent' })
    const panel = await aiPanel()

    expect(await panel.findByText('AI is analysing this ticket…')).toBeInTheDocument()
  })

  it('shows the server message when a decision is rejected', async () => {
    server.use(
      http.post(`${API_BASE_URL}/tickets/:id/ai-suggestion/accept`, () =>
        HttpResponse.json({ detail: 'This suggestion already has a decision' }, { status: 409 }),
      ),
    )
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'agent' })
    const panel = await aiPanel()

    await user.click(await panel.findByRole('button', { name: 'Accept suggestion' }))

    expect(await panel.findByText('This suggestion already has a decision')).toBeInTheDocument()
  })
})

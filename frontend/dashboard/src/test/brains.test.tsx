import CssBaseline from '@mui/material/CssBaseline'
import { ThemeProvider } from '@mui/material/styles'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Brains } from '../api/types'
import { AiBrainPanel } from '../components/AiBrainPanel'
import { theme } from '../theme/theme'

const base = { by: '', plan: '', install: '', site: '', local: false, installed: true, signed_in: false, signs_in_in_terminal: false, active: false }
let brains: Brains
const calls: { url: string; init?: RequestInit }[] = []

beforeEach(() => {
  calls.length = 0
  brains = {
    active: 'codex', sign_in: null,
    brains: [
      { ...base, id: 'ollama', label: 'Ollama (local)', local: true, signed_in: null },
      { ...base, id: 'claude', label: 'Claude Code', by: 'Anthropic', signed_in: true },
      { ...base, id: 'codex', label: 'OpenAI Codex', by: 'OpenAI', active: true },
      { ...base, id: 'gemini', label: 'Gemini CLI', by: 'Google', installed: false, signed_in: null, install: 'npm install -g @google/gemini-cli' },
    ],
  }
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init })
    if (url === '/api/v1/ai/brains') return new Response(JSON.stringify(brains))
    if (url.endsWith('/sign-in')) return new Response(JSON.stringify({ id: 'codex', state: 'open', url: 'https://auth.openai.test/authorize', code: '', message: 'Choose your account on the sign-in page.' }))
    return new Response('{}', { status: 404 })
  }))
})
afterEach(() => vi.unstubAllGlobals())

const show = () => render(<ThemeProvider theme={theme}><CssBaseline /><AiBrainPanel onChanged={() => {}} /></ThemeProvider>)

describe('AI brain', () => {
  it('lists every brain with its real state in the dropdown', async () => {
    show()
    fireEvent.mouseDown(await screen.findByRole('combobox', { name: 'Brain' }))
    const list = screen.getByRole('listbox')
    for (const name of ['Ollama (local)', 'Claude Code', 'OpenAI Codex', 'Gemini CLI']) expect(within(list).getByText(name)).toBeInTheDocument()
    expect(within(list).getByText('Signed in')).toBeInTheDocument()
    expect(within(list).getByText('Not installed')).toBeInTheDocument()
  })

  it("opens the provider's own sign-in page in a new tab", async () => {
    const tab = { location: { href: '' }, close: vi.fn() }
    vi.stubGlobal('open', vi.fn(() => tab))
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Sign in with your OpenAI account' }))
    await vi.waitFor(() => expect(tab.location.href).toBe('https://auth.openai.test/authorize'))
    expect(calls.some((c) => c.url === '/api/v1/ai/brains/codex/sign-in' && c.init?.method === 'POST')).toBe(true)
    expect(await screen.findByText(/Choose your account/)).toBeInTheDocument()
  })

  it('shows how to install a tool that is missing', async () => {
    brains = { ...brains, active: 'gemini', brains: brains.brains.map((b) => ({ ...b, active: b.id === 'gemini' })) }
    show()
    expect(await screen.findByText('npm install -g @google/gemini-cli')).toBeInTheDocument()
  })
})

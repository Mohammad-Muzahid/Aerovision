import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Link from '@mui/material/Link'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../api/client'
import type { Brain, BrainId, BrainSignIn } from '../api/types'
import { useCan } from '../hooks/authContext'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'
import { Panel } from './Panel'

function stateOf(b: Brain): { label: string; colour: 'success' | 'warning' | 'default' | 'error' } {
  if (b.local) return { label: 'Runs on this computer', colour: 'success' }
  if (!b.installed) return { label: 'Not installed', colour: 'default' }
  if (b.signed_in === true) return { label: 'Signed in', colour: 'success' }
  if (b.signed_in === false) return { label: 'Not signed in', colour: 'warning' }
  return { label: 'Installed', colour: 'default' }
}

function Command({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 1 }}>
      <Box component="code" sx={{ flex: 1, minWidth: 0, overflowX: 'auto', whiteSpace: 'nowrap', fontFamily: tokens.fontMono, fontSize: 12,
        px: 1.5, py: 1, borderRadius: 1, border: `1px solid ${tokens.border}`, bgcolor: tokens.bg }}>{text}</Box>
      <Button size="small" onClick={() => { void navigator.clipboard?.writeText(text).then(() => setCopied(true)) }}>{copied ? 'Copied' : 'Copy'}</Button>
    </Box>
  )
}

/**
 * Which AI brain the assistant thinks with: the local Ollama model, or Claude Code, OpenAI Codex or Gemini CLI
 * signed in with your own subscription. Signing in opens the provider's own page; AeroVision never sees a
 * password or token (the tool keeps its own login in a folder private to AeroVision).
 */
export function AiBrainPanel({ onChanged }: { onChanged: () => void }) {
  const [nonce, setNonce] = useState(0)
  const [flow, setFlow] = useState<BrainSignIn | null>(null)
  const waiting = flow?.state === 'open' || flow?.state === 'starting'
  const data = usePolling((s) => api.brains(s), waiting ? 3000 : 15000, nonce)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const isAdmin = useCan('admin')
  const brains = data.data?.brains ?? []
  const active = brains.find((b) => b.active) ?? brains[0]
  const live = data.data?.sign_in && flow ? data.data.sign_in : flow // follow the sign-in while it finishes
  const reload = () => setNonce((n) => n + 1)

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try { await fn() } catch (e) { setError(e instanceof Error ? e.message : String(e)) } finally { setBusy(false); reload() }
  }
  const choose = (id: BrainId) => run(async () => { await api.saveSettings({ ai_brain: id }); setFlow(null); onChanged() })
  const signIn = (b: Brain) => {
    const page = window.open('', '_blank') // opened on the click so the browser allows it; pointed at the sign-in page below
    void run(async () => {
      try {
        const s = await api.brainSignIn(b.id)
        setFlow(s)
        if (s.url && page) page.location.href = s.url
        else page?.close()
      } catch (e) { page?.close(); throw e }
    })
  }

  return (
    <Panel title="AI brain" subtitle="Which AI answers on the AI Assistant page. Connect a subscription you already have, or keep the free local model.">
      {!active ? <Typography color="text.secondary">{data.error ?? 'Loading…'}</Typography> : (
        <Box sx={{ display: 'grid', gap: 2 }}>
          <TextField select size="small" label="Brain" value={active.id} disabled={busy || !isAdmin} onChange={(e) => void choose(e.target.value as BrainId)}
            sx={{ maxWidth: 420 }} helperText={isAdmin ? undefined : 'Only an admin can change the brain'}>
            {brains.map((b) => (
              <MenuItem key={b.id} value={b.id}>
                <Box sx={{ display: 'flex', width: '100%', gap: 1, alignItems: 'center' }}>
                  <span>{b.label}</span>
                  <Typography variant="caption" color="text.secondary" sx={{ ml: 'auto' }}>{stateOf(b).label}</Typography>
                </Box>
              </MenuItem>
            ))}
          </TextField>

          <Box sx={{ border: `1px solid ${tokens.border}`, borderRadius: 1, p: 2 }} aria-label={`${active.label} connection`} role="region">
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
              <Typography variant="h3">{active.label}</Typography>
              <Chip size="small" label={stateOf(active).label} color={stateOf(active).colour} variant="outlined" />
              <Typography variant="caption" color="text.secondary" sx={{ ml: { sm: 'auto' } }}>{active.by} · needs {active.plan}</Typography>
            </Box>

            {active.local && (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Free and private: questions never leave this computer. The model names are under Region and local AI models below.
              </Typography>
            )}

            {!active.local && !active.installed && (
              <Box sx={{ mt: 1 }}>
                <Typography variant="body2">Install {active.label} on this computer first, then come back and sign in:</Typography>
                <Command text={active.install} />
                {active.site && <Link href={active.site} target="_blank" rel="noreferrer" variant="caption">About {active.label}</Link>}
              </Box>
            )}

            {!active.local && active.installed && active.signed_in === true && (
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 1, flexWrap: 'wrap' }}>
                <Typography variant="body2" sx={{ flex: 1 }}>Connected with your {active.by} account. The assistant answers with it now.</Typography>
                <Button size="small" color="inherit" disabled={busy || !isAdmin}
                  onClick={() => window.confirm(`Disconnect ${active.label} from AeroVision? Your own use of ${active.label} elsewhere is not affected.`) && void run(() => api.brainSignOut(active.id))}>
                  Disconnect
                </Button>
              </Box>
            )}

            {!active.local && active.installed && active.signed_in !== true && (
              active.signs_in_in_terminal ? (
                <Box sx={{ mt: 1 }}>
                  <Typography variant="body2">{active.label} signs in on its own screen. Run this in Terminal, choose “Sign in with Google”, then come back:</Typography>
                  {active.terminal_command && <Command text={active.terminal_command} />}
                  <Button size="small" sx={{ mt: 1 }} onClick={reload}>I have signed in: check again</Button>
                </Box>
              ) : (
                <Box sx={{ mt: 1.5, display: 'grid', gap: 1.5 }}>
                  {!live || live.id !== active.id || live.state === 'failed' ? (
                    <Box>
                      <Button variant="contained" disabled={busy || !isAdmin} onClick={() => signIn(active)}>
                        {busy ? 'Opening…' : `Sign in with your ${active.by} account`}
                      </Button>
                      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.75 }}>
                        Opens {active.by}’s own sign-in page in a new tab. AeroVision never sees your password.
                      </Typography>
                    </Box>
                  ) : live.state === 'done' ? (
                    <Alert severity="success">Signed in. <Button size="small" onClick={() => { setFlow(null); reload() }}>Refresh</Button></Alert>
                  ) : (
                    <Box sx={{ display: 'grid', gap: 1 }}>
                      <Alert severity="info">
                        {live.message}{' '}
                        {live.url && <Link href={live.url} target="_blank" rel="noreferrer">Open the sign-in page again</Link>}
                      </Alert>
                      <Box component="form" onSubmit={(e) => { e.preventDefault(); void run(async () => { setFlow(await api.brainSignInCode(code)); setCode('') }) }}
                        sx={{ display: 'flex', gap: 1 }}>
                        <TextField size="small" fullWidth label="Code from the sign-in page (only if it shows one)" value={code} onChange={(e) => setCode(e.target.value)} />
                        <Button type="submit" variant="outlined" disabled={busy || code.trim().length < 4}>Send</Button>
                        <Button color="inherit" onClick={() => void run(async () => { await api.brainSignInCancel(); setFlow(null) })}>Cancel</Button>
                      </Box>
                    </Box>
                  )}
                  {live?.id === active.id && live.state === 'failed' && <Alert severity="error">{live.message}</Alert>}
                </Box>
              )
            )}

            {!active.local && (
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
                Each question and the live figures it needs (counts, zones, alerts) go to {active.by}. Camera images never do:
                scene review and runbook search stay on the local Ollama models. {active.label} answers with its own tools switched off.
              </Typography>
            )}
          </Box>
          {error && <Alert severity="error" onClose={() => setError(null)}>{error}</Alert>}
        </Box>
      )}
    </Panel>
  )
}

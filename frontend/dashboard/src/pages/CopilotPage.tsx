import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import SendOutlined from '@mui/icons-material/SendOutlined'
import StorageOutlined from '@mui/icons-material/StorageOutlined'
import { useState } from 'react'
import { api } from '../api/client'
import type { CopilotAnswer } from '../api/types'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'

interface Msg { role: 'user' | 'assistant'; content: string; meta?: CopilotAnswer; error?: boolean }

const SUGGESTIONS = [
  'Which zones are busiest right now?',
  'Are any cameras offline? Why?',
  'How many unique people are in view across cameras?',
  'A zone is over capacity. What should I do?',
  'What were the busiest hours this week?',
]

const TOOL_LABEL: Record<string, string> = {
  get_cameras: 'Live cameras', get_zones: 'Live zones', get_alerts: 'Alerts', get_reid_summary: 'Re-ID',
  get_floor: 'Floor positions', get_history: 'Stored history', get_model_performance: 'Model performance',
}

function Bubble({ m }: { m: Msg }) {
  const mine = m.role === 'user'
  return (
    <Box sx={{ display: 'flex', justifyContent: mine ? 'flex-end' : 'flex-start' }}>
      <Box sx={{ maxWidth: '85%', p: 1.5, borderRadius: 2, bgcolor: mine ? tokens.accentSoft : tokens.surfaceRaised,
        border: `1px solid ${m.error ? tokens.status.critical : tokens.border}` }}>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>{m.content}</Typography>
        {m.meta && (
          <Box sx={{ mt: 1, display: 'flex', flexWrap: 'wrap', gap: 0.5, alignItems: 'center' }}>
            {[...new Map(m.meta.citations.map((c) => [`${c.kind}:${c.name}:${c.detail}`, c])).values()].map((c) => (
              <Chip key={`${c.kind}:${c.name}:${c.detail}`} size="small" variant="outlined"
                icon={c.kind === 'runbook' ? <DescriptionOutlined /> : <StorageOutlined />}
                label={c.kind === 'runbook' ? c.detail.split(' > ').slice(-1)[0] : (TOOL_LABEL[c.name] ?? c.name)}
                title={c.kind === 'runbook' ? `${c.name} · ${c.detail}` : `${c.name} · ${c.detail}`} />
            ))}
            <Typography variant="caption" sx={{ color: tokens.textFaint, ml: 0.5 }}>
              {m.meta.model} · {m.meta.seconds} s{m.meta.citations.length === 0 ? ' · no data used' : ''}
            </Typography>
          </Box>
        )}
      </Box>
    </Box>
  )
}

export function CopilotPage() {
  const status = usePolling((s) => api.aiStatus(s), 5000)
  const [refresh, setRefresh] = useState(0)
  const observations = usePolling((s) => api.observations(s), 10000, refresh)
  const { cameras } = useCameras(5000)
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [camera, setCamera] = useState('')
  const [looking, setLooking] = useState(false)
  const [vlmError, setVlmError] = useState<string | null>(null)
  const ready = status.data?.state === 'ready'
  const visionReady = (status.data?.local_state ?? status.data?.state) === 'ready' // scene review always uses the local model
  const live = cameras.filter((c) => c.stats?.state === 'live')
  const cam = camera || live[0]?.id || ''

  const ask = async (q: string) => {
    const question = q.trim()
    if (!question || busy) return
    const history = messages.filter((m) => !m.error).map(({ role, content }) => ({ role, content }))
    setMessages((ms) => [...ms, { role: 'user', content: question }])
    setInput('')
    setBusy(true)
    try {
      const a = await api.ask(question, history)
      setMessages((ms) => [...ms, { role: 'assistant', content: a.answer, meta: a }])
    } catch (e) {
      setMessages((ms) => [...ms, { role: 'assistant', content: e instanceof Error ? e.message : String(e), error: true }])
    } finally {
      setBusy(false)
    }
  }
  const look = async () => {
    setLooking(true)
    setVlmError(null)
    try {
      await api.describe(cam)
      setRefresh((n) => n + 1)
    } catch (e) {
      setVlmError(e instanceof Error ? e.message : String(e))
    } finally {
      setLooking(false)
    }
  }

  return (
    <>
      <PageHeader title="AI Assistant"
        purpose="Ask about operations in plain language. Answers use only live platform data and the runbooks, and show which." />
      {status.data && !ready && (
        <Alert severity={status.data.state === 'starting' ? 'info' : 'warning'} sx={{ mb: 2 }}>
          {status.data.state === 'starting' ? 'The assistant is starting (checking models, indexing runbooks)…' : status.data.problem}
        </Alert>
      )}
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 3fr) minmax(320px, 2fr)' } }}>
        <Panel title="Ask" subtitle={status.data?.chat_model ? `${status.data.brain && status.data.brain !== 'ollama' ? status.data.provider : `${status.data.chat_model} on this Mac (Ollama)`} · read-only: it cannot change anything` : ''}>
          <Box sx={{ display: 'grid', gap: 1.5, minHeight: 360, alignContent: 'start', maxHeight: 560, overflowY: 'auto', mb: 2 }}
            aria-live="polite">
            {messages.length === 0 && (
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                {SUGGESTIONS.map((s) => <Chip key={s} label={s} onClick={() => ask(s)} disabled={!ready} />)}
              </Box>
            )}
            {messages.map((m, i) => <Bubble key={i} m={m} />)}
            {busy && <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}><CircularProgress size={16} /><Typography variant="caption" color="text.secondary">Looking at the data…</Typography></Box>}
          </Box>
          <Box component="form" onSubmit={(e) => { e.preventDefault(); void ask(input) }} sx={{ display: 'flex', gap: 1 }}>
            <TextField fullWidth size="small" placeholder={ready ? 'Ask a question…' : 'Waiting for the assistant…'} value={input}
              onChange={(e) => setInput(e.target.value)} disabled={!ready || busy} slotProps={{ htmlInput: { maxLength: 2000, 'aria-label': 'Question' } }} />
            <Button type="submit" variant="contained" disabled={!ready || busy || !input.trim()} endIcon={<SendOutlined />}>Ask</Button>
          </Box>
        </Panel>

        <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
          <Panel title="Scene review (VLM)" subtitle={`${status.data?.vision_model ?? 'Vision model'} describes a camera still · every finding needs a person to confirm`}>
            <Box sx={{ display: 'flex', gap: 1, mb: 1.5 }}>
              <TextField select size="small" label="Camera" value={cam} onChange={(e) => setCamera(e.target.value)} sx={{ flex: 1 }} disabled={!live.length}>
                {live.map((c) => <MenuItem key={c.id} value={c.id}>{c.name}</MenuItem>)}
              </TextField>
              <Button variant="outlined" onClick={look} disabled={!visionReady || !cam || looking}>{looking ? 'Looking…' : 'Describe scene'}</Button>
            </Box>
            {!live.length && <Typography variant="caption" color="text.secondary">Needs a live camera.</Typography>}
            {vlmError && <Alert severity="error" sx={{ mb: 1 }}>{vlmError}</Alert>}
            <Box sx={{ display: 'grid', gap: 1.25, maxHeight: 460, overflowY: 'auto' }}>
              {(observations.data ?? []).map((o) => (
                <Box key={o.id} sx={{ p: 1.25, borderRadius: 1, border: `1px solid ${tokens.border}`, opacity: o.review === 'dismissed' ? 0.55 : 1 }}>
                  <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                    <Typography variant="body2" sx={{ fontWeight: 600, flex: 1 }}>{o.camera_name}</Typography>
                    <Typography variant="caption" color="text.secondary">{new Date(o.at).toLocaleTimeString()} · {o.seconds} s</Typography>
                  </Box>
                  <Typography variant="body2" sx={{ my: 0.5 }}>{o.summary}</Typography>
                  {o.findings.map((f, i) => (
                    <Typography key={i} variant="caption" sx={{ display: 'block', color: f.concern ? tokens.status.warning : 'text.secondary' }}>
                      {f.concern ? '⚠ ' : '• '}{f.what}
                    </Typography>
                  ))}
                  <Box sx={{ display: 'flex', gap: 1, mt: 1, alignItems: 'center' }}>
                    {o.review === 'needs_review' ? (
                      <>
                        <Chip size="small" label="Needs review" color="warning" variant="outlined" />
                        <Box sx={{ flex: 1 }} />
                        <Button size="small" onClick={async () => { await api.review(o.id, 'confirmed'); setRefresh((n) => n + 1) }}>Confirm</Button>
                        <Button size="small" color="inherit" onClick={async () => { await api.review(o.id, 'dismissed'); setRefresh((n) => n + 1) }}>Dismiss</Button>
                      </>
                    ) : (
                      <>
                        <Chip size="small" label={o.review === 'confirmed' ? 'Confirmed by operator' : 'Dismissed'} variant="outlined" />
                        {o.review === 'confirmed' && (
                          <Button size="small" onClick={async () => {
                            try { const inc = await api.incidentFromVlm(o.id); setVlmError(null); window.location.assign(`/incidents#${inc.id}`) }
                            catch (e) { setVlmError(e instanceof Error ? e.message : String(e)) }
                          }}>Open incident</Button>
                        )}
                      </>
                    )}
                  </Box>
                </Box>
              ))}
            </Box>
          </Panel>
          <Typography variant="caption" color="text.secondary">
            {status.data?.brain && status.data.brain !== 'ollama'
              ? `Questions and the live figures they need go to ${status.data.provider}; camera images never leave this Mac (scene review runs locally).`
              : 'Runs locally: questions and camera images never leave this Mac.'}{' '}
            Searches {status.data?.runbook_sections ?? '—'} sections from {status.data?.runbook_files ?? '—'} runbooks and docs.
            AI makes mistakes; check answers against the cited data.
          </Typography>
        </Box>
      </Box>
    </>
  )
}

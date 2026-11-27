import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import IconButton from '@mui/material/IconButton'
import AddOutlined from '@mui/icons-material/AddOutlined'
import DeleteOutlineOutlined from '@mui/icons-material/DeleteOutlineOutlined'
import SendOutlined from '@mui/icons-material/SendOutlined'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { CopilotAnswer } from '../api/types'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'

interface Msg { role: 'user' | 'assistant'; content: string; meta?: Omit<CopilotAnswer, 'answer'> | null; error?: boolean }

const LAST_KEY = 'aerovision.assistant.conversation'
const remember = (id: string | null) => { try { if (id) localStorage.setItem(LAST_KEY, id); else localStorage.removeItem(LAST_KEY) } catch { /* storage blocked */ } }
const recalled = () => { try { return localStorage.getItem(LAST_KEY) } catch { return null } }

function when(iso: string) {
  const d = new Date(iso)
  const today = new Date()
  return d.toDateString() === today.toDateString()
    ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString([], { day: 'numeric', month: 'short' })
}

const SUGGESTIONS = [
  'Which zones are busiest right now?',
  'Are any cameras offline? Why?',
  'How many unique people are in view across cameras?',
  'A zone is over capacity. What should I do?',
  'What were the busiest hours this week?',
]

function Bubble({ m }: { m: Msg }) {
  const mine = m.role === 'user'
  return (
    <Box sx={{ display: 'flex', justifyContent: mine ? 'flex-end' : 'flex-start' }}>
      <Box sx={{ maxWidth: '85%', p: 1.5, borderRadius: 2, bgcolor: mine ? tokens.accentSoft : tokens.surfaceRaised,
        border: `1px solid ${m.error ? tokens.status.critical : tokens.border}` }}>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>{m.content}</Typography>
        {m.meta && (
          <Typography variant="caption" component="div" sx={{ mt: 0.75, color: tokens.textFaint }}>
            {m.meta.model} · {m.meta.seconds} s
          </Typography>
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
  const [conversationId, setConversationId] = useState<string | null>(recalled)
  const [listKey, setListKey] = useState(0)
  const list = usePolling((s) => api.conversations(s), 60000, listKey)
  const [loadError, setLoadError] = useState<string | null>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [camera, setCamera] = useState('')
  const [looking, setLooking] = useState(false)
  const [vlmError, setVlmError] = useState<string | null>(null)
  const ready = status.data?.state === 'ready'
  const visionReady = (status.data?.local_state ?? status.data?.state) === 'ready' // scene review always uses the local model
  const live = cameras.filter((c) => c.stats?.state === 'live')
  const cam = camera || live[0]?.id || ''

  // open the conversation that was open last time, or the one picked from the list
  useEffect(() => {
    remember(conversationId)
    if (!conversationId) { setMessages([]); return }
    const controller = new AbortController()
    api.conversation(conversationId, controller.signal)
      .then(({ data }) => { setMessages(data.messages.map((m) => ({ role: m.role, content: m.content, meta: m.meta }))); setLoadError(null) })
      .catch((e) => {
        if (controller.signal.aborted) return
        if (e instanceof Error && 'status' in e && (e as { status: number }).status === 404) setConversationId(null)
        else setLoadError(e instanceof Error ? e.message : String(e))
      })
    return () => controller.abort()
  }, [conversationId])
  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight }) }, [messages, busy])

  const newChat = () => { setConversationId(null); setMessages([]); setInput('') }
  const remove = async (id: string) => {
    if (!window.confirm('Delete this conversation? This cannot be undone.')) return
    try {
      await api.deleteConversation(id)
      if (id === conversationId) newChat()
      setListKey((n) => n + 1)
    } catch (e) { setLoadError(e instanceof Error ? e.message : String(e)) }
  }

  const ask = async (q: string) => {
    const question = q.trim()
    if (!question || busy) return
    setMessages((ms) => [...ms, { role: 'user', content: question }])
    setInput('')
    setBusy(true)
    try {
      const { answer, ...meta } = await api.ask(question, conversationId)
      setMessages((ms) => [...ms, { role: 'assistant', content: answer, meta }])
      if (meta.conversation_id && meta.conversation_id !== conversationId) {
        setConversationId(meta.conversation_id)
      }
      setListKey((n) => n + 1)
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
        purpose="Ask about operations in plain language. Answers use only live platform data and the runbooks. Conversations are saved, so you can come back and continue them." />
      {status.data && !ready && (
        <Alert severity={status.data.state === 'starting' ? 'info' : 'warning'} sx={{ mb: 2 }}>
          {status.data.state === 'starting' ? 'The assistant is starting (checking models, indexing runbooks)…' : status.data.problem}
        </Alert>
      )}
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 3fr) minmax(320px, 2fr)' } }}>
        <Panel title="Ask" subtitle={status.data?.chat_model ? `${status.data.brain && status.data.brain !== 'ollama' ? status.data.provider : `${status.data.chat_model} on this Mac (Ollama)`} · read-only: it cannot change anything` : ''}>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '200px minmax(0, 1fr)' } }}>
          <Box component="nav" aria-label="Conversations" sx={{ display: 'grid', gap: 0.5, alignContent: 'start',
            maxHeight: { xs: 180, md: 620 }, overflowY: 'auto', pr: { md: 1.5 }, borderRight: { md: `1px solid ${tokens.border}` } }}>
            <Button size="small" variant="outlined" startIcon={<AddOutlined />} onClick={newChat} disabled={busy} sx={{ mb: 0.5 }}>New chat</Button>
            {(list.data ?? []).length === 0 && (
              <Typography variant="caption" color="text.secondary" sx={{ px: 0.5 }}>Your conversations are saved here.</Typography>
            )}
            {(list.data ?? []).map((c) => (
              <Box key={c.id} sx={{ display: 'flex', alignItems: 'center', borderRadius: 1,
                bgcolor: c.id === conversationId ? tokens.accentSoft : 'transparent', '&:hover .del': { opacity: 1 } }}>
                <Box component="button" type="button" onClick={() => !busy && setConversationId(c.id)} title={c.title}
                  sx={{ flex: 1, minWidth: 0, textAlign: 'left', border: 0, bgcolor: 'transparent', color: 'inherit', font: 'inherit',
                    cursor: busy ? 'default' : 'pointer', py: 0.75, px: 1 }}>
                  <Typography variant="body2" noWrap>{c.title}</Typography>
                  <Typography variant="caption" color="text.secondary">{when(c.updated_at)}</Typography>
                </Box>
                <IconButton className="del" size="small" aria-label={`Delete conversation ${c.title}`} onClick={() => void remove(c.id)}
                  sx={{ opacity: { xs: 1, md: c.id === conversationId ? 1 : 0 } }}>
                  <DeleteOutlineOutlined fontSize="small" />
                </IconButton>
              </Box>
            ))}
          </Box>
          <Box sx={{ minWidth: 0 }}>
          {loadError && <Alert severity="error" sx={{ mb: 1 }}>{loadError}</Alert>}
          <Box ref={scroller} sx={{ display: 'grid', gap: 1.5, minHeight: 360, alignContent: 'start', maxHeight: 560, overflowY: 'auto', mb: 2 }}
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
          </Box>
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
            AI makes mistakes; check important answers on the dashboards.
          </Typography>
        </Box>
      </Box>
    </>
  )
}

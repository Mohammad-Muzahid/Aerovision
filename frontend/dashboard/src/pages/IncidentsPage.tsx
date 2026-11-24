import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import ErrorOutlineOutlined from '@mui/icons-material/ErrorOutlineOutlined'
import ReportProblemOutlined from '@mui/icons-material/ReportProblemOutlined'
import { useState } from 'react'
import { api } from '../api/client'
import type { Incident, IncidentSeverity } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { KpiCard } from '../components/KpiCard'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCan } from '../hooks/authContext'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'

const SEV_COLOUR: Record<IncidentSeverity, string> = {
  critical: tokens.status.critical, high: tokens.status.warning, medium: tokens.status.info, low: tokens.status.idle,
}
const STATUS_LABEL = { open: 'Open', acknowledged: 'Acknowledged', resolved: 'Resolved', closed: 'Closed' } as const
const ago = (iso: string) => {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000)
  return s < 60 ? `${Math.round(s)} s ago` : s < 3600 ? `${Math.floor(s / 60)} min ago` : s < 86400 ? `${Math.floor(s / 3600)} h ago` : `${Math.floor(s / 86400)} d ago`
}

function Detail({ inc, onChange, canAct }: { inc: Incident; onChange: () => void; canAct: boolean }) {
  const [note, setNote] = useState('')
  const [owner, setOwner] = useState(inc.owner)
  const [cause, setCause] = useState('')
  const [error, setError] = useState<string | null>(null)
  const run = async (fn: () => Promise<unknown>) => {
    setError(null)
    try { await fn(); onChange() } catch (e) { setError(e instanceof Error ? e.message : String(e)) }
  }
  const active = inc.status === 'open' || inc.status === 'acknowledged'
  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <Box>
        <Typography variant="overline" color="text.secondary">{inc.id} · {inc.source === 'alert' ? 'from an alert' : inc.source === 'vlm' ? 'from a confirmed VLM finding' : 'opened by hand'}</Typography>
        <Typography variant="h3">{inc.title}</Typography>
        <Box sx={{ display: 'flex', gap: 1, mt: 1, flexWrap: 'wrap' }}>
          <Chip size="small" label={inc.severity} sx={{ textTransform: 'capitalize', borderColor: SEV_COLOUR[inc.severity], color: SEV_COLOUR[inc.severity] }} variant="outlined" />
          <Chip size="small" label={STATUS_LABEL[inc.status]} />
          {Object.entries(inc.evidence).map(([k, v]) => <Chip key={k} size="small" variant="outlined" label={`${k}: ${v}`} />)}
        </Box>
      </Box>
      {inc.root_cause && <Alert severity="info">Root cause: {inc.root_cause}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}
      {canAct && inc.status !== 'closed' && (
        <Box sx={{ display: 'grid', gap: 1.5 }}>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <TextField size="small" label="Owner" value={owner} onChange={(e) => setOwner(e.target.value)} sx={{ flex: 1 }} />
            <Button variant="outlined" disabled={!owner.trim() || owner === inc.owner} onClick={() => run(() => api.assignIncident(inc.id, owner))}>Assign</Button>
          </Box>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <TextField size="small" label="Add a note" value={note} onChange={(e) => setNote(e.target.value)} sx={{ flex: 1 }} />
            <Button variant="outlined" disabled={!note.trim()} onClick={() => run(async () => { await api.noteIncident(inc.id, note); setNote('') })}>Add</Button>
          </Box>
          {active && (
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
              <TextField size="small" label="Root cause (to resolve)" value={cause} onChange={(e) => setCause(e.target.value)} sx={{ flex: 1 }} multiline maxRows={4} />
              <Button variant="contained" disabled={cause.trim().length < 5} onClick={() => run(() => api.setIncidentStatus(inc.id, 'resolved', '', cause))}>Resolve</Button>
            </Box>
          )}
          <Box sx={{ display: 'flex', gap: 1 }}>
            {inc.status === 'open' && <Button onClick={() => run(() => api.setIncidentStatus(inc.id, 'acknowledged'))}>Acknowledge</Button>}
            {inc.status === 'resolved' && <Button onClick={() => run(() => api.setIncidentStatus(inc.id, 'closed'))}>Close</Button>}
            {inc.status === 'resolved' && <Button color="inherit" onClick={() => run(() => api.setIncidentStatus(inc.id, 'open', 'Reopened'))}>Reopen</Button>}
          </Box>
        </Box>
      )}
      <Box>
        <Typography variant="overline" color="text.secondary">Timeline</Typography>
        <Box component="ol" sx={{ m: 0, pl: 2, display: 'grid', gap: 1 }}>
          {[...inc.timeline].reverse().map((e, i) => (
            <Box component="li" key={i}>
              <Typography variant="body2"><b>{e.action}</b> · {e.actor} · <span style={{ color: tokens.textFaint }}>{new Date(e.at).toLocaleString()}</span></Typography>
              {e.note && <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'pre-wrap' }}>{e.note}</Typography>}
            </Box>
          ))}
        </Box>
      </Box>
    </Box>
  )
}

export function IncidentsPage() {
  const [refresh, setRefresh] = useState(0)
  const data = usePolling((s) => api.incidents(s), 3000, refresh)
  const canAct = useCan('operator')
  const [filter, setFilter] = useState<'active' | 'all'>('active')
  const [selected, setSelected] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ title: '', severity: 'medium' as IncidentSeverity, note: '' })
  const [formError, setFormError] = useState<string | null>(null)
  const all = data.data?.incidents ?? []
  const rows = filter === 'active' ? all.filter((i) => i.status === 'open' || i.status === 'acknowledged') : all
  const current = all.find((i) => i.id === selected) ?? rows[0]
  const bump = () => setRefresh((n) => n + 1)

  return (
    <>
      <PageHeader title="Incidents" purpose="Problems someone owns, from detection to closure. Alerts open them automatically."
        action={canAct && <Button variant="contained" onClick={() => setCreating(true)}>New incident</Button>} />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', md: 'repeat(3, minmax(0, 1fr))' }, mb: 2 }}>
        <KpiCard label="Active" icon={ReportProblemOutlined} value={data.data ? String(data.data.counts.active) : null} hint="Open or acknowledged" />
        <KpiCard label="Critical active" icon={ErrorOutlineOutlined} value={data.data ? String(data.data.counts.critical_active) : null} hint="Zones over capacity and similar" />
        <KpiCard label="All incidents" icon={ReportProblemOutlined} value={data.data ? String(data.data.counts.total) : null} hint="Kept in data/incidents.json" />
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(0, 3fr)' } }}>
        <Panel title="Queue" subtitle="Most severe first" action={
          <ToggleButtonGroup size="small" exclusive value={filter} onChange={(_, v) => v && setFilter(v)}>
            <ToggleButton value="active">Active</ToggleButton><ToggleButton value="all">All</ToggleButton>
          </ToggleButtonGroup>} flush>
          {rows.length ? (
            <Box role="list">
              {rows.map((i) => (
                <Box key={i.id} role="listitem" onClick={() => setSelected(i.id)} sx={{ display: 'flex', gap: 1.5, px: 2, py: 1.25, cursor: 'pointer',
                  borderBottom: `1px solid ${tokens.border}`, bgcolor: current?.id === i.id ? tokens.accentSoft : 'transparent' }}>
                  <Box sx={{ width: 4, borderRadius: 1, bgcolor: SEV_COLOUR[i.severity] }} />
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Typography variant="body2" noWrap sx={{ fontWeight: 600 }}>{i.title}</Typography>
                    <Typography variant="caption" color="text.secondary">{i.id} · {STATUS_LABEL[i.status]} · {i.severity} · {i.owner || 'unassigned'} · {ago(i.created_at)}</Typography>
                  </Box>
                </Box>
              ))}
            </Box>
          ) : <EmptyState icon={ReportProblemOutlined} title={filter === 'active' ? 'No active incidents' : 'No incidents yet'}
            detail="Camera offline and over-capacity alerts open incidents here; you can also open one by hand." />}
        </Panel>
        <Panel title="Details">
          {current ? <Detail key={current.id} inc={current} onChange={bump} canAct={canAct} />
            : <Typography variant="caption" color="text.secondary">Select an incident.</Typography>}
        </Panel>
      </Box>
      <Dialog open={creating} onClose={() => setCreating(false)} fullWidth maxWidth="sm">
        <DialogTitle>New incident</DialogTitle>
        <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
          <TextField label="What happened" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          <TextField select label="Severity" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value as IncidentSeverity })}>
            {(['low', 'medium', 'high', 'critical'] as const).map((s) => <MenuItem key={s} value={s} sx={{ textTransform: 'capitalize' }}>{s}</MenuItem>)}
          </TextField>
          <TextField label="Note (optional)" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} multiline minRows={2} />
          {formError && <Alert severity="error">{formError}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreating(false)}>Cancel</Button>
          <Button variant="contained" disabled={form.title.trim().length < 3} onClick={async () => {
            try {
              const inc = await api.createIncident(form)
              setCreating(false); setForm({ title: '', severity: 'medium', note: '' }); setSelected(inc.id); setFilter('active'); bump()
            } catch (e) { setFormError(e instanceof Error ? e.message : String(e)) }
          }}>Open incident</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}

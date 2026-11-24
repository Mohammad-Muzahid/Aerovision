import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import CheckCircleOutline from '@mui/icons-material/CheckCircleOutlined'
import ErrorOutline from '@mui/icons-material/ErrorOutlined'
import LockOutlined from '@mui/icons-material/LockOutlined'
import { useState } from 'react'
import { api } from '../api/client'
import type { UserRow } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useAuth, useCan } from '../hooks/authContext'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'

const ROLES: UserRow['role'][] = ['viewer', 'operator', 'admin']
const ROLE_HELP = { viewer: 'sees everything, changes nothing', operator: 'handles alerts, incidents, cameras on/off, VLM review', admin: 'also settings, users, adding cameras, calibration' }

function Users() {
  const { me } = useAuth()
  const [refresh, setRefresh] = useState(0)
  const users = usePolling((s) => api.users(s), 30000, refresh)
  const [form, setForm] = useState({ username: '', password: '', role: 'operator' as UserRow['role'] })
  const [error, setError] = useState<string | null>(null)
  const run = async (fn: () => Promise<unknown>) => {
    setError(null)
    try { await fn(); setRefresh((n) => n + 1) } catch (e) { setError(e instanceof Error ? e.message : String(e)) }
  }
  return (
    <Box sx={{ display: 'grid', gap: 1.5 }}>
      {(users.data ?? []).map((u) => (
        <Box key={u.username} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Typography variant="body2" sx={{ flex: 1, fontWeight: 600 }}>{u.username}{u.username === me?.username ? ' (you)' : ''}</Typography>
          <TextField select size="small" value={u.role} onChange={(e) => run(() => api.setUserRole(u.username, e.target.value as UserRow['role']))} sx={{ width: 130 }}>
            {ROLES.map((r) => <MenuItem key={r} value={r}>{r}</MenuItem>)}
          </TextField>
          <Button size="small" color="inherit" disabled={u.username === me?.username} onClick={() => run(() => api.removeUser(u.username))}>Remove</Button>
        </Box>
      ))}
      <Box component="form" onSubmit={(e) => { e.preventDefault(); void run(async () => { await api.addUser(form.username, form.password, form.role); setForm({ ...form, username: '', password: '' }) }) }}
        sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr 130px auto' }, gap: 1, mt: 1 }}>
        <TextField size="small" label="New username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} autoComplete="off" />
        <TextField size="small" label="Password (10+ characters)" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} autoComplete="new-password" />
        <TextField select size="small" label="Role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as UserRow['role'] })}>
          {ROLES.map((r) => <MenuItem key={r} value={r}>{r}</MenuItem>)}
        </TextField>
        <Button type="submit" variant="outlined" disabled={!form.username || form.password.length < 10}>Add user</Button>
      </Box>
      {error && <Alert severity="error">{error}</Alert>}
      <Typography variant="caption" color="text.secondary">
        {ROLES.map((r) => `${r}: ${ROLE_HELP[r]}`).join(' · ')}
      </Typography>
    </Box>
  )
}

export function SecurityPage() {
  const isAdmin = useCan('admin')
  const { me } = useAuth()
  const overview = usePolling((s) => api.securityOverview(s), 15000)
  const audit = usePolling((s) => api.audit(s), 10000)
  const o = overview.data

  if (!isAdmin) {
    return (
      <>
        <PageHeader title="Security & Privacy" purpose="Who accessed what, and how personal data is protected." />
        <Panel title="Admins only"><EmptyState icon={LockOutlined} title="This page needs the admin role" detail="Ask an admin for access." /></Panel>
      </>
    )
  }
  return (
    <>
      <PageHeader title="Security & Privacy" purpose="Who accessed what, what data exists where, and how long it is kept." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '1fr 1fr' }, mb: 2 }}>
        <Panel title="Checks" subtitle="Measured on the running API">
          <Box sx={{ display: 'grid', gap: 1 }}>
            {(o?.checks ?? []).map((c) => (
              <Box key={c.name} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
                {c.ok ? <CheckCircleOutline sx={{ fontSize: 18, color: tokens.status.healthy }} /> : <ErrorOutline sx={{ fontSize: 18, color: tokens.status.warning }} />}
                <Box>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>{c.name} <span style={{ color: c.ok ? tokens.status.healthy : tokens.status.warning, fontWeight: 400 }}>· {c.ok ? 'yes' : 'no'}</span></Typography>
                  <Typography variant="caption" color="text.secondary">{c.detail}</Typography>
                </Box>
              </Box>
            ))}
          </Box>
        </Panel>
        <Panel title="Personal data" subtitle="What exists, where, and for how long">
          <Typography variant="overline" color="text.secondary">Memory only</Typography>
          {(o?.memory_only ?? []).map((m) => (
            <Typography key={m.what} variant="body2">{m.what}: <span style={{ color: tokens.textMuted }}>{m.kept}{m.count != null ? ` · ${m.count} now` : ''}</span></Typography>
          ))}
          <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>Stored</Typography>
          <Typography variant="body2">
            {o?.database.configured
              ? `PostgreSQL: counts only (zone occupancy, alerts, camera states, handovers), kept ${o.database.retention_days} days · ${o.database.purged} old rows deleted`
              : 'No database: nothing is stored beyond configuration files'}
          </Typography>
          <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>Never stored</Typography>
          <Typography variant="body2">{o?.never_stored.join(' · ')}</Typography>
        </Panel>
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '1fr 1fr' }, mb: 2 }}>
        <Panel title="Users and roles">{me?.auth ? <Users /> : <Typography variant="caption" color="text.secondary">Sign-in is switched off (AEROVISION_AUTH_ENABLED=false).</Typography>}</Panel>
        <Panel title="Files in data/" subtitle="Configuration and logs on this machine" flush>
          <Table size="small">
            <TableHead><TableRow><TableCell>File</TableCell><TableCell align="right">Size</TableCell><TableCell>Permissions</TableCell></TableRow></TableHead>
            <TableBody>
              {(o?.files ?? []).map((f) => (
                <TableRow key={f.file}>
                  <TableCell sx={{ fontFamily: tokens.fontMono }}>{f.file}</TableCell>
                  <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{(f.bytes / 1024).toFixed(1)} KB</TableCell>
                  <TableCell sx={{ fontFamily: tokens.fontMono, color: f.private ? tokens.status.healthy : tokens.status.warning }}>{f.mode} {f.private ? 'owner only' : 'readable by others'}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      </Box>
      <Panel title="Audit log" subtitle="Every change and sign-in, newest first (request bodies are never logged)" flush>
        <Box sx={{ maxHeight: 420, overflow: 'auto' }}>
          <Table size="small" stickyHeader>
            <TableHead><TableRow><TableCell>When</TableCell><TableCell>Who</TableCell><TableCell>What</TableCell><TableCell>Target</TableCell><TableCell>Result</TableCell></TableRow></TableHead>
            <TableBody>
              {(audit.data ?? []).map((a, i) => (
                <TableRow key={i}>
                  <TableCell sx={{ fontFamily: tokens.fontMono, whiteSpace: 'nowrap' }}>{new Date(a.at).toLocaleString()}</TableCell>
                  <TableCell>{a.actor}</TableCell>
                  <TableCell sx={{ fontFamily: tokens.fontMono }}>{a.action}</TableCell>
                  <TableCell sx={{ fontFamily: tokens.fontMono, maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis' }}>{a.target}</TableCell>
                  <TableCell sx={{ fontFamily: tokens.fontMono }}>{a.detail && typeof a.detail === 'object' && 'status' in a.detail ? String((a.detail as { status: number }).status) : a.detail ? String(a.detail).slice(0, 60) : ''}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      </Panel>
    </>
  )
}

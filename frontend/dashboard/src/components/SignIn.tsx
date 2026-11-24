import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../api/client'
import { tokens } from '../theme/tokens'

/** Sign-in, or creating the first admin when no user exists yet (allowed only on this machine). */
export function SignIn({ setup, onDone }: { setup: boolean; onDone: () => void }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (setup && password !== confirm) { setError('The passwords do not match'); return }
    setBusy(true)
    setError(null)
    try {
      await (setup ? api.setup(username, password) : api.login(username, password))
      onDone()
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }
  return (
    <Box sx={{ minHeight: '100vh', display: 'grid', placeItems: 'center', p: 2, bgcolor: tokens.bg }}>
      <Paper component="form" onSubmit={submit} sx={{ p: 4, width: '100%', maxWidth: 400, display: 'grid', gap: 2 }}>
        <Box>
          <Typography variant="h2" sx={{ fontSize: 20, fontWeight: 600 }}>AeroVision 3D</Typography>
          <Typography variant="body2" color="text.secondary">
            {setup ? 'Create the first admin account. This works only on the machine running the platform.' : 'Sign in to see the cameras and data.'}
          </Typography>
        </Box>
        <TextField label="Username" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus />
        <TextField label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
          autoComplete={setup ? 'new-password' : 'current-password'} required helperText={setup ? 'At least 10 characters' : undefined} />
        {setup && <TextField label="Repeat password" type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" required />}
        {error && <Alert severity="error">{error}</Alert>}
        <Button type="submit" variant="contained" disabled={busy}>{busy ? 'Please wait…' : setup ? 'Create admin and sign in' : 'Sign in'}</Button>
      </Paper>
    </Box>
  )
}

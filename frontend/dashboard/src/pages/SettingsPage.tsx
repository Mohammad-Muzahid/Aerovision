import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import Slider from '@mui/material/Slider'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { api } from '../api/client'
import type { RuntimeValues } from '../api/types'
import { PageHeader } from '../components/PageHeader'
import { AiBrainPanel } from '../components/AiBrainPanel'
import { Panel } from '../components/Panel'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'

const DETECTION: (keyof RuntimeValues)[] = ['model_weights', 'detection_image_size', 'detection_confidence', 'luggage_confidence']
const FIXED_LABEL: Record<string, string> = {
  inference_backend: 'Inference backend', max_cameras: 'Maximum cameras', reid_enabled: 'Re-ID', ai_enabled: 'AI assistant',
  database: 'Database', redis: 'Redis', kafka: 'Kafka', environment: 'Environment',
}

function Field({ label, help, children }: { label: string; help: string; children: React.ReactNode }) {
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '240px 1fr' }, gap: { xs: 0.5, md: 2 }, alignItems: 'center', py: 1 }}>
      <Box>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>{label}</Typography>
        <Typography variant="caption" color="text.secondary">{help}</Typography>
      </Box>
      <Box sx={{ maxWidth: 420 }}>{children}</Box>
    </Box>
  )
}

function CameraImages() {
  const [refresh, setRefresh] = useState(0)
  const cams = usePolling((s) => api.cameras(s), 30000, refresh)
  const [error, setError] = useState<string | null>(null)
  const toggle = async (id: string, mirror: boolean) => {
    setError(null)
    try { await api.setCameraMirror(id, mirror); setRefresh((n) => n + 1) } catch (e) { setError(e instanceof Error ? e.message : String(e)) }
  }
  return (
    <>
      {(cams.data ?? []).map((c) => (
        <Field key={c.id} label={c.name} help={c.kind === 'webcam' ? 'Computer camera' : 'Network or phone camera'}>
          <TextField select size="small" label="Mirror" value={c.mirror ? 'on' : 'off'} onChange={(e) => void toggle(c.id, e.target.value === 'on')} sx={{ minWidth: 200 }}>
            <MenuItem value="off">Off: as the camera sends it</MenuItem>
            <MenuItem value="on">On: flipped left-right</MenuItem>
          </TextField>
        </Field>
      ))}
      {cams.data && !cams.data.length && <Typography variant="caption" color="text.secondary">No cameras yet.</Typography>}
      {error && <Alert severity="error" sx={{ mt: 1 }}>{error}</Alert>}
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
        Applies at once, without saving. Zones and calibration are drawn on the image, so redraw them after changing this.
      </Typography>
    </>
  )
}

function Conf({ value, onChange, label }: { value: number; onChange: (v: number) => void; label: string }) {
  return (
    <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
      <Slider value={value} min={0.05} max={0.95} step={0.05} onChange={(_, v) => onChange(v as number)} aria-label={label} />
      <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 13, width: 40 }}>{value.toFixed(2)}</Typography>
    </Box>
  )
}

export function SettingsPage() {
  const [refresh, setRefresh] = useState(0)
  const server = usePolling((s) => api.settings(s), 60000, refresh)
  const [edits, setDraft] = useState<RuntimeValues | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const base = server.data?.values
  const draft = edits ?? base ?? null
  const changed = base && draft ? (Object.keys(draft) as (keyof RuntimeValues)[]).filter((k) => k !== 'ai_brain' && draft[k] !== base[k]) : [] // the brain saves on its own panel
  const restarts = changed.some((k) => DETECTION.includes(k))
  const set = <K extends keyof RuntimeValues>(k: K, v: RuntimeValues[K]) => setDraft((d) => { const cur = d ?? base; return cur ? { ...cur, [k]: v } : d })

  const save = async () => {
    if (!draft) return
    setBusy(true)
    setMessage(null)
    try {
      const r = await api.saveSettings(Object.fromEntries(changed.map((k) => [k, draft[k]])))
      setMessage({ ok: true, text: `Saved ${r.changed.length} setting(s).${r.cameras_restarted ? ' Live cameras are restarting with the new detector.' : ''}` })
      setDraft(null)
      setRefresh((n) => n + 1)
    } catch (e) {
      setMessage({ ok: false, text: e instanceof Error ? e.message : String(e) })
    } finally {
      setBusy(false)
    }
  }

  if (!draft || !server.data) {
    return <><PageHeader title="Settings" purpose="Detection, Re-ID, alerts and AI settings." /><Typography color="text.secondary">{server.error ?? 'Loading…'}</Typography></>
  }
  const opts = server.data.options
  return (
    <>
      <PageHeader title="Settings" purpose="Change detection, Re-ID, alert and AI settings while the platform runs. Saved on this machine."
        action={
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Button disabled={!changed.length || busy} onClick={() => setDraft(null)}>Undo changes</Button>
            <Button variant="contained" disabled={!changed.length || busy} onClick={save}>{busy ? 'Saving…' : `Save${changed.length ? ` (${changed.length})` : ''}`}</Button>
          </Box>
        } />
      {restarts && <Alert severity="warning" sx={{ mb: 2 }}>Detection changes restart the live cameras: a few seconds without video.</Alert>}
      {message && <Alert severity={message.ok ? 'success' : 'error'} sx={{ mb: 2 }} onClose={() => setMessage(null)}>{message.text}</Alert>}
      <Box sx={{ display: 'grid', gap: 2 }}>
        <Panel title="Detection" subtitle="Which YOLO model runs and how sure it must be. See Model Performance for measured speed and accuracy.">
          <Field label="Model" help="Larger finds more small bags, but is slower">
            <TextField select size="small" fullWidth value={draft.model_weights} onChange={(e) => set('model_weights', e.target.value)}>
              {opts.model_weights.map((m) => <MenuItem key={m} value={m}>{m.split('/').pop()}</MenuItem>)}
            </TextField>
          </Field>
          <Field label="Input size" help="Pixels the model sees; larger finds smaller objects">
            <TextField select size="small" fullWidth value={draft.detection_image_size} onChange={(e) => set('detection_image_size', Number(e.target.value))}>
              {opts.detection_image_size.map((s) => <MenuItem key={s} value={s}>{s} px</MenuItem>)}
            </TextField>
          </Field>
          <Field label="People: minimum confidence" help="Higher means fewer false people, more missed ones">
            <Conf value={draft.detection_confidence} onChange={(v) => set('detection_confidence', v)} label="People confidence" />
          </Field>
          <Field label="Luggage: minimum confidence" help="Bags score lower than people; keep this lower">
            <Conf value={draft.luggage_confidence} onChange={(v) => set('luggage_confidence', v)} label="Luggage confidence" />
          </Field>
        </Panel>
        <Panel title="Cameras" subtitle="Mirror an image, for example a front-facing camera that shows you reversed">
          <CameraImages />
        </Panel>
        <Panel title="Re-ID" subtitle="How alike two people must look to be linked across cameras">
          <Field label="Link threshold" help="At or above: linked at once. Higher: fewer wrong links, more missed ones">
            <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
              <Slider value={draft.reid_threshold} min={0.3} max={0.95} step={0.01} onChange={(_, v) => set('reid_threshold', v as number)} aria-label="Re-ID threshold" />
              <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 13, width: 40 }}>{draft.reid_threshold.toFixed(2)}</Typography>
            </Box>
          </Field>
          <Field label="Candidate threshold" help="Between this and the link threshold: the person waits for more images before a decision. Below it: a new person">
            <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
              <Slider value={Math.min(draft.reid_threshold_low, draft.reid_threshold)} min={0.2} max={0.95} step={0.01} onChange={(_, v) => set('reid_threshold_low', v as number)} aria-label="Re-ID candidate threshold" />
              <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 13, width: 40 }}>{Math.min(draft.reid_threshold_low, draft.reid_threshold).toFixed(2)}</Typography>
            </Box>
          </Field>
        </Panel>
        <Panel title="Alerts" subtitle="How long a condition must last before an alert is raised or cleared">
          {([
            ['camera_offline_after', 'Camera offline after', 'Seconds without frames', 3, 300],
            ['over_capacity_after', 'Zone over capacity after', 'Seconds above capacity', 1, 300],
            ['clear_after', 'Clear after', 'Seconds the condition must be gone', 0, 120],
          ] as const).map(([k, label, help, min, max]) => (
            <Field key={k} label={label} help={help}>
              <TextField size="small" type="number" value={draft[k]} onChange={(e) => set(k, Number(e.target.value))}
                slotProps={{ htmlInput: { min, max, step: 1 }, input: { endAdornment: <Typography variant="caption" color="text.secondary">s</Typography> } }} />
            </Field>
          ))}
        </Panel>
        <Panel title="Privacy">
          <Field label="Pixelate faces" help="Heads are pixelated in the live view and in stills sent to the VLM">
            <TextField select size="small" value={draft.privacy_blur ? 'on' : 'off'} onChange={(e) => set('privacy_blur', e.target.value === 'on')}>
              <MenuItem value="on">On (recommended)</MenuItem><MenuItem value="off">Off</MenuItem>
            </TextField>
          </Field>
          <Field label="Keep history for" help="Stored counts older than this are deleted every hour">
            <TextField size="small" type="number" value={draft.history_retention_days} onChange={(e) => set('history_retention_days', Number(e.target.value))}
              slotProps={{ htmlInput: { min: 1, max: 3650 }, input: { endAdornment: <Typography variant="caption" color="text.secondary">days</Typography> } }} />
          </Field>
        </Panel>
        <AiBrainPanel onChanged={() => setRefresh((n) => n + 1)} />
        <Panel title="Region and local AI models">
          <Field label="Time zone" help="Used for busiest hours and alerts per day (IANA name)">
            <TextField size="small" fullWidth value={draft.timezone} onChange={(e) => set('timezone', e.target.value)} />
          </Field>
          <Field label="Assistant model" help="Local Ollama chat model, used when the AI brain is Ollama">
            <TextField size="small" fullWidth value={draft.ai_chat_model} onChange={(e) => set('ai_chat_model', e.target.value)} />
          </Field>
          <Field label="Vision model" help="Local Ollama vision model for scene review (always local)">
            <TextField size="small" fullWidth value={draft.ai_vision_model} onChange={(e) => set('ai_vision_model', e.target.value)} />
          </Field>
        </Panel>
        <Panel title="Set in .env" subtitle="Infrastructure and limits; change them in the .env file and restart the API">
          <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 3, rowGap: 1 }}>
            {Object.entries(server.data.fixed).map(([k, v]) => (
              <Box key={k} sx={{ display: 'contents' }}>
                <Typography component="dt" variant="caption" color="text.secondary">{FIXED_LABEL[k] ?? k}</Typography>
                <Typography component="dd" sx={{ m: 0, fontFamily: tokens.fontMono, fontSize: 12 }}>{typeof v === 'boolean' ? (v ? 'on' : 'off') : String(v)}</Typography>
              </Box>
            ))}
          </Box>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>
            Cameras are managed on <RouterLink to="/" style={{ color: tokens.accent }}>Command Centre</RouterLink>, zones on{' '}
            <RouterLink to="/vision" style={{ color: tokens.accent }}>Computer Vision</RouterLink>, calibration on{' '}
            <RouterLink to="/spatial" style={{ color: tokens.accent }}>3D Spatial View</RouterLink>.
          </Typography>
        </Panel>
      </Box>
    </>
  )
}

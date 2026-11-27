import type { FloorLayout } from '../config/floorPlan'
import type { AuditEntry, Incident, Incidents, IncidentSeverity, IncidentStatus, SecurityOverview, UserRow, RuntimeValues, SettingsResponse, AiStatus, RoomScan, Brains, BrainSignIn, CopilotAnswer, Conversation, ConversationSummary, VlmObservation, Alerts, Camera, CameraCreate, ComponentStatus, BenchRun, CalibrationOut, EdgeStatus, CurrentModel, GpuResponse, HardwareResponse, History, Pt, Reid, Spatial, HealthResponse, Occupancy, Zone, ZoneIn } from './types'

const BASE = import.meta.env.VITE_API_BASE_URL ?? ''

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** A typed GET that also reports the measured round-trip time in milliseconds. */
export async function getJson<T>(path: string, signal?: AbortSignal): Promise<{ data: T; ms: number }> {
  const start = performance.now()
  const res = await fetch(`${BASE}${path}`, { signal, headers: { Accept: 'application/json' } })
  const ms = performance.now() - start
  if (res.status === 401 && !path.startsWith('/api/v1/auth/')) window.dispatchEvent(new Event('aerovision:signed-out'))
  if (!res.ok) throw new ApiError(res.status, `${path} answered ${res.status}`)
  return { data: (await res.json()) as T, ms }
}

/** POST/DELETE helper. FastAPI error bodies carry a `detail` that is shown to the user as is. */
export async function send<T>(method: 'POST' | 'PUT' | 'PATCH' | 'DELETE', path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (res.status === 401 && !path.startsWith('/api/v1/auth/')) window.dispatchEvent(new Event('aerovision:signed-out'))
  if (!res.ok) {
    let message = `${method} ${path} answered ${res.status}`
    try {
      const detail = ((await res.json()) as { detail?: unknown }).detail
      if (typeof detail === 'string') message = detail
      else if (Array.isArray(detail) && detail[0]?.msg) message = String(detail[0].msg)
    } catch { /* not JSON */ }
    throw new ApiError(res.status, message)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

export const cameraSnapshotUrl = (id: string) => `${BASE}/api/v1/cameras/${id}/snapshot`
export const cameraStreamUrl = (id: string) => `${BASE}/api/v1/cameras/${id}/stream`

export const api = {
  health: (s?: AbortSignal) => getJson<HealthResponse>('/health', s),
  systemStatus: (s?: AbortSignal) => getJson<ComponentStatus[]>('/api/v1/system/status', s),
  hardware: (s?: AbortSignal) => getJson<HardwareResponse>('/api/v1/system/hardware', s),
  currentModel: (s?: AbortSignal) => getJson<CurrentModel>('/api/v1/models/current', s),
  benchmarks: (s?: AbortSignal) => getJson<BenchRun[]>('/api/v1/models/benchmarks', s),
  history: (days: number, bucket: string, s?: AbortSignal) =>
    getJson<History>(`/api/v1/analytics/history?days=${days}&bucket=${bucket}`, s),
  aiStatus: (s?: AbortSignal) => getJson<AiStatus>('/api/v1/ai/status', s),
  scanRoom: (cameraId: string, fov: number) => send<RoomScan>('POST', `/api/v1/spatial/scan/${encodeURIComponent(cameraId)}?fov=${fov}`),
  brains: (s?: AbortSignal) => getJson<Brains>('/api/v1/ai/brains', s),
  brainSignIn: (id: string) => send<BrainSignIn>('POST', `/api/v1/ai/brains/${encodeURIComponent(id)}/sign-in`),
  brainSignInCode: (code: string) => send<BrainSignIn>('POST', '/api/v1/ai/brains/sign-in/code', { code }),
  brainSignInCancel: () => send<{ state: string }>('POST', '/api/v1/ai/brains/sign-in/cancel'),
  brainSignOut: (id: string) => send<{ state: string }>('POST', `/api/v1/ai/brains/${encodeURIComponent(id)}/sign-out`),
  ask: (question: string, conversationId: string | null) =>
    send<CopilotAnswer>('POST', '/api/v1/ai/ask', { question, conversation_id: conversationId }),
  conversations: (s?: AbortSignal) => getJson<ConversationSummary[]>('/api/v1/ai/conversations', s),
  conversation: (id: string, s?: AbortSignal) => getJson<Conversation>(`/api/v1/ai/conversations/${id}`, s),
  renameConversation: (id: string, title: string) => send<{ status: string }>('PATCH', `/api/v1/ai/conversations/${id}`, { title }),
  deleteConversation: (id: string) => send<{ status: string }>('DELETE', `/api/v1/ai/conversations/${id}`),
  describe: (cameraId: string) => send<VlmObservation>('POST', `/api/v1/ai/vlm/${cameraId}`),
  observations: (s?: AbortSignal) => getJson<VlmObservation[]>('/api/v1/ai/vlm', s),
  review: (id: string, decision: 'confirmed' | 'dismissed') =>
    send<VlmObservation>('POST', `/api/v1/ai/vlm/${id}/review`, { decision }),
  settings: (s?: AbortSignal) => getJson<SettingsResponse>('/api/v1/settings', s),
  saveSettings: (changes: Partial<RuntimeValues>) =>
    send<{ values: RuntimeValues; changed: string[]; cameras_restarted: boolean }>('PUT', '/api/v1/settings', changes),
  me: (s?: AbortSignal) => getJson<import('../hooks/authContext').Me>('/api/v1/auth/me', s),
  setup: (username: string, password: string) => send<{ username: string; role: string }>('POST', '/api/v1/auth/setup', { username, password }),
  login: (username: string, password: string) => send<{ username: string; role: string }>('POST', '/api/v1/auth/login', { username, password }),
  logout: () => send<{ ok: boolean }>('POST', '/api/v1/auth/logout'),
  incidents: (s?: AbortSignal) => getJson<Incidents>('/api/v1/incidents', s),
  createIncident: (body: { title: string; severity: IncidentSeverity; note?: string; camera_id?: string; zone_id?: string }) =>
    send<Incident>('POST', '/api/v1/incidents', body),
  incidentFromVlm: (obsId: string) => send<Incident>('POST', `/api/v1/incidents/from-vlm/${obsId}`),
  setIncidentStatus: (id: string, status: IncidentStatus, note = '', root_cause = '') =>
    send<Incident>('POST', `/api/v1/incidents/${id}/status`, { status, note, root_cause }),
  assignIncident: (id: string, owner: string) => send<Incident>('POST', `/api/v1/incidents/${id}/assign`, { owner }),
  noteIncident: (id: string, text: string) => send<Incident>('POST', `/api/v1/incidents/${id}/notes`, { text }),
  securityOverview: (s?: AbortSignal) => getJson<SecurityOverview>('/api/v1/security/overview', s),
  audit: (s?: AbortSignal) => getJson<AuditEntry[]>('/api/v1/security/audit?limit=200', s),
  users: (s?: AbortSignal) => getJson<UserRow[]>('/api/v1/auth/users', s),
  addUser: (username: string, password: string, role: UserRow['role']) => send<UserRow>('POST', '/api/v1/auth/users', { username, password, role }),
  setUserRole: (username: string, role: UserRow['role']) => send<UserRow>('PUT', `/api/v1/auth/users/${username}`, { role }),
  removeUser: (username: string) => send<void>('DELETE', `/api/v1/auth/users/${username}`),
  spatial: (s?: AbortSignal) => getJson<Spatial>('/api/v1/spatial', s),
  layout: (s?: AbortSignal) => getJson<FloorLayout>('/api/v1/spatial/layout', s),
  saveLayout: (layout: FloorLayout, shift: [number, number]) => send<FloorLayout>('PUT', '/api/v1/spatial/layout', { ...layout, shift }),
  calibrations: (s?: AbortSignal) => getJson<CalibrationOut[]>('/api/v1/calibration', s),
  saveCalibration: (cameraId: string, image_points: Pt[], floor_points: Pt[]) =>
    send<CalibrationOut>('PUT', `/api/v1/calibration/${cameraId}`, { image_points, floor_points }),
  deleteCalibration: (cameraId: string) => send<void>('DELETE', `/api/v1/calibration/${cameraId}`),
  reid: (s?: AbortSignal) => getJson<Reid>('/api/v1/reid', s),
  edge: (s?: AbortSignal) => getJson<EdgeStatus>('/api/v1/edge', s),
  gpu: (s?: AbortSignal) => getJson<GpuResponse>('/api/v1/system/gpu', s),
  cameras: (s?: AbortSignal) => getJson<Camera[]>('/api/v1/cameras', s),
  addCamera: (body: CameraCreate) => send<Camera>('POST', '/api/v1/cameras', body),
  removeCamera: (id: string) => send<void>('DELETE', `/api/v1/cameras/${id}`),
  startCamera: (id: string) => send<Camera>('POST', `/api/v1/cameras/${id}/start`),
  stopCamera: (id: string) => send<Camera>('POST', `/api/v1/cameras/${id}/stop`),
  setCameraMirror: (id: string, mirror: boolean) => send<Camera>('PATCH', `/api/v1/cameras/${id}`, { mirror }),
  zones: (s?: AbortSignal) => getJson<Zone[]>('/api/v1/zones', s),
  addZone: (body: ZoneIn) => send<Zone>('POST', '/api/v1/zones', body),
  updateZone: (id: string, body: ZoneIn) => send<Zone>('PUT', `/api/v1/zones/${id}`, body),
  deleteZone: (id: string) => send<void>('DELETE', `/api/v1/zones/${id}`),
  alerts: (s?: AbortSignal) => getJson<Alerts>('/api/v1/alerts', s),
  occupancy: (s?: AbortSignal) => getJson<Occupancy>('/api/v1/analytics/occupancy', s),
}

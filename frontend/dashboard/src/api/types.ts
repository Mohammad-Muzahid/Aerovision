// Mirrors the API's response models (backend/schemas). Keep in step with the backend.
export type ComponentState = 'healthy' | 'degraded' | 'down' | 'not_configured'

export interface ComponentStatus {
  name: string
  state: ComponentState
  detail: string
  phase: string | null
}

export interface HealthResponse {
  status: string
  service: string
  version: string
}

export interface ReadinessResponse {
  ready: boolean
  components: ComponentStatus[]
}

export interface HardwareResponse {
  machine: string
  system: string
  torch_installed: boolean
  torch_version: string | null
  mps_available: boolean
  cuda_available: boolean
  cuda_devices: string[]
  selected_backend: string
  best_device: 'cpu' | 'mps' | 'cuda'
}

export type SourceKind = 'webcam' | 'stream' | 'file'
export type CameraState = 'starting' | 'live' | 'reconnecting' | 'stopped'

export interface TrackOut {
  track_id: number
  label: string
  confidence: number
  age_seconds: number
  global_id: string | null
}

/** Every number is measured by the pipeline while it runs; null means not measured yet. */
export interface CameraStats {
  state: CameraState
  last_error: string | null
  device: string | null
  resolution: [number, number] | null
  capture_fps: number | null
  processed_fps: number | null
  dropped_frames: number
  stage_ms: Record<string, number | null>
  counts: Record<string, number>
  active_tracks: TrackOut[]
  unique_track_ids: number
  frames_processed: number
  /** capture time of the newest processed frame, Unix seconds */
  last_frame_at: number | null
  uptime_seconds: number | null
}

export interface Camera {
  id: string
  name: string
  kind: SourceKind
  target: string
  enabled: boolean
  mirror: boolean
  created_at: string
  stats: CameraStats | null
}

export interface CameraCreate {
  name: string
  kind: SourceKind
  target: string
}

export type ZoneKind = 'queue' | 'check_in' | 'security' | 'gate' | 'baggage' | 'general'
export type ZoneLevel = 'normal' | 'busy' | 'over' | 'unset'

export interface ZoneStats {
  occupancy: number
  peak: number
  entries: number
  exits: number
  level: ZoneLevel
  longest_dwell_seconds: number | null
  mean_dwell_seconds: number | null
  completed_visits: number
}

export interface Zone {
  id: string
  camera_id: string
  name: string
  kind: ZoneKind
  points: [number, number][]
  capacity: number | null
  /** null while the zone's camera is not live */
  stats: ZoneStats | null
}

export interface ZoneIn {
  camera_id: string
  name: string
  kind: ZoneKind
  points: [number, number][]
  capacity: number | null
}

export interface Alert {
  id: string
  type: string
  severity: 'warning' | 'critical'
  title: string
  detail: string
  source_id: string
  raised_at: string
  cleared_at: string | null
}

export interface Alerts {
  active: Alert[]
  recent: Alert[]
}

export interface Occupancy {
  sample_seconds: number
  zones: Zone[]
  samples: ({ at: string } & Record<string, number | null | string>)[]
}

export interface GpuResponse {
  available: boolean
  utilisation_pct: number | null
  memory_in_use_bytes: number | null
  source: 'macos-ioreg' | 'nvidia-smi' | null
}

export interface Identity {
  global_id: string
  first_seen: string
  last_seen: string
  cameras: string[]
  current_cameras: string[]
  sightings: number
  match_similarity: number | null
}

export interface Handover {
  from_camera: string
  to_camera: string
  count: number
  mean_transit_seconds: number | null
}

export interface Reid {
  enabled: boolean
  state: 'off' | 'loading' | 'running' | 'failed'
  error: string | null
  device: string | null
  model: string | null
  threshold: number | null
  threshold_low: number | null
  ttl_seconds: number | null
  crops_embedded: number
  crops_dropped: number
  embed_ms: number | null
  active_people: number
  identities_in_window: number
  cross_camera: number
  linked_tracks: number
  handovers: Handover[]
  transitions: { from_camera: string; to_camera: string; distance_m: number; min_seconds: number }[]
  pending_tracks: number
  refused_unreachable: number
  identities: Identity[]
}

export interface EdgeStatus {
  role: 'edge' | 'site' | 'edge+site' | 'standalone'
  site_mtls: boolean
  uplink: {
    site_url: string
    node_id: string
    connected: boolean
    mtls: boolean
    backlog: number
    sent: number
    dropped: number
    last_success: string | null
    last_error: string | null
  } | null
  nodes: { node: string; last_seq: number; events: number; rejected: number; last_seen: string | null; via_mtls: boolean }[]
}

export type Pt = [number, number]

export interface CalibrationOut {
  camera_id: string
  image_points: Pt[]
  floor_points: Pt[]
  error_m: number
  coverage: Pt[]
}

export interface Spatial {
  width: number
  height: number
  cell: number
  window_seconds: number
  people: {
    id: string
    x: number
    y: number
    cameras: string[]
    trail: Pt[]
    height_m: number | null
    method: 'single' | 'fused' | 'triangulated'
  }[]
  cameras: {
    camera_id: string
    error_m: number
    coverage: Pt[]
    position: [number, number, number] | null
    hfov_deg: number | null
    focal_estimated: boolean
  }[]
  density: { col: number; row: number; person_seconds: number }[]
}

export interface BenchRow {
  model: string
  format: string
  image_size: number
  device: string
  status: 'ok' | 'skipped' | 'failed'
  reason?: string
  frames?: number
  latency_ms?: { median: number; p90: number; mean: number }
  fps?: number
  export_seconds?: number | null
  accuracy?: { dataset: string; caveat: string; map50: number; classes: Record<string, { ap50: number; recall: number }> }
}

export interface BenchRun {
  id: string
  started_at: string
  commit: string | null
  machine: { system: string; machine: string; chip: string | null; torch: string; ultralytics: string; mps: boolean; cuda: boolean }
  frames: number
  frame_size: [number, number]
  note: string
  runs: BenchRow[]
}

export interface CurrentModel {
  detector: string
  image_size: number
  person_confidence: number
  luggage_confidence: number
  tracker: string
  reid: string | null
  reid_threshold: number | null
  backend_setting: string
}

export interface History {
  available: boolean
  reason?: string
  timezone?: string
  days?: number
  bucket?: string
  series?: { zone_id: string; zone_name: string; bucket: string; mean: number; peak: number; capacity: number | null; samples: number }[]
  hour_of_day?: { zone_id: string; zone_name: string; hour: number; mean: number; peak: number }[]
  alerts_per_day?: { day: string; type: string; count: number }[]
  handovers?: { from_camera: string; to_camera: string; count: number; mean_transit_seconds: number | null }[]
  stored?: Record<string, number>
  current_zones?: string[]
}

export interface AiStatus {
  state: 'off' | 'starting' | 'ready' | 'unavailable'
  problem: string | null
  provider?: string
  chat_model?: string
  embed_model?: string
  vision_model?: string
  runbook_files?: number
  runbook_sections?: number
  brain?: BrainId
  local_state?: AiStatus['state']
}

export type BrainId = 'ollama' | 'claude' | 'codex' | 'gemini'
export interface Brain {
  id: BrainId; label: string; by: string; plan: string; install: string; site: string; active: boolean; local: boolean
  installed: boolean; signed_in: boolean | null; signs_in_in_terminal: boolean; terminal_command?: string
}
export interface BrainSignIn { id: BrainId; state: 'starting' | 'open' | 'done' | 'failed'; url: string; code: string; message: string }
export interface Brains { active: BrainId; brains: Brain[]; sign_in: BrainSignIn | null }

export interface Citation { kind: 'tool' | 'runbook'; name: string; detail: string }
export interface CopilotAnswer { answer: string; citations: Citation[]; model: string; seconds: number; rounds: number; conversation_id?: string }
export interface ConversationSummary { id: string; title: string; created_at: string; updated_at: string; messages: number }
export interface ConversationMessage { role: 'user' | 'assistant'; content: string; at: string; meta: Omit<CopilotAnswer, 'answer'> | null }
export interface Conversation { id: string; messages: ConversationMessage[] }

export interface VlmObservation {
  id: string
  camera_id: string
  camera_name: string
  at: string
  summary: string
  people_estimate: number | null
  findings: { what: string; concern: boolean }[]
  model: string
  seconds: number
  review: 'needs_review' | 'confirmed' | 'dismissed'
  raw_ok: boolean
}

export interface RuntimeValues {
  model_weights: string
  detection_image_size: number
  detection_confidence: number
  luggage_confidence: number
  reid_threshold: number
  reid_threshold_low: number
  camera_offline_after: number
  over_capacity_after: number
  clear_after: number
  timezone: string
  ai_chat_model: string
  ai_vision_model: string
  privacy_blur: boolean
  ai_brain: BrainId
  history_retention_days: number
}

export interface SettingsResponse {
  values: RuntimeValues
  options: { model_weights: string[]; detection_image_size: number[] }
  fixed: Record<string, string | number | boolean>
}

export type IncidentStatus = 'open' | 'acknowledged' | 'resolved' | 'closed'
export type IncidentSeverity = 'low' | 'medium' | 'high' | 'critical'
export interface Incident {
  id: string
  title: string
  severity: IncidentSeverity
  status: IncidentStatus
  source: 'alert' | 'vlm' | 'manual'
  source_id: string
  created_at: string
  updated_at: string
  owner: string
  root_cause: string
  evidence: Record<string, string>
  timeline: { at: string; actor: string; action: string; note: string }[]
}
export interface Incidents { counts: { active: number; critical_active: number; total: number }; incidents: Incident[] }

export interface SecurityOverview {
  checks: { name: string; ok: boolean; detail: string }[]
  files: { file: string; bytes: number; mode: string; private: boolean }[]
  database: { configured: boolean; rows: Record<string, number> | null; retention_days: number; purged: number }
  memory_only: { what: string; kept: string; count: number | null }[]
  never_stored: string[]
  users: number | null
}
export interface AuditEntry { at: string; actor: string; action: string; target: string; detail: unknown }
export interface UserRow { username: string; role: 'viewer' | 'operator' | 'admin'; created_at: string }

export interface RoomScan {
  width: number; height: number; fov_deg: number
  points: number[] // x, y, z per point (metres; x right, y up, z away from the camera)
  colours: number[] // r, g, b per point
  depth_min: number; depth_max: number; seconds: number; model: string
}

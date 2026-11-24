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
  ttl_seconds: number | null
  crops_embedded: number
  crops_dropped: number
  embed_ms: number | null
  active_people: number
  identities_in_window: number
  cross_camera: number
  linked_tracks: number
  handovers: Handover[]
  identities: Identity[]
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
  people: { id: string; x: number; y: number; cameras: string[]; trail: Pt[] }[]
  cameras: { camera_id: string; error_m: number; coverage: Pt[] }[]
  density: { col: number; row: number; person_seconds: number }[]
}

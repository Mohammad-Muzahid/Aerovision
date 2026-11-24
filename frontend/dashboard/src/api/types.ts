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

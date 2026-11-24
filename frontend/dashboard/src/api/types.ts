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

import type { SvgIconComponent } from '@mui/icons-material'
import AnalyticsOutlined from '@mui/icons-material/AnalyticsOutlined'
import ChatOutlined from '@mui/icons-material/ChatOutlined'
import DashboardOutlined from '@mui/icons-material/DashboardOutlined'
import FlightTakeoffOutlined from '@mui/icons-material/FlightTakeoffOutlined'
import FingerprintOutlined from '@mui/icons-material/FingerprintOutlined'
import MonitorHeartOutlined from '@mui/icons-material/MonitorHeartOutlined'
import PolicyOutlined from '@mui/icons-material/PolicyOutlined'
import ReportProblemOutlined from '@mui/icons-material/ReportProblemOutlined'
import SettingsOutlined from '@mui/icons-material/SettingsOutlined'
import SpeedOutlined from '@mui/icons-material/SpeedOutlined'
import ThreeDRotationOutlined from '@mui/icons-material/ThreeDRotationOutlined'
import VideocamOutlined from '@mui/icons-material/VideocamOutlined'
import ViewInArOutlined from '@mui/icons-material/ViewInArOutlined'

export interface NavSection {
  path: string
  label: string
  icon: SvgIconComponent
  group: 'Operations' | 'Vision' | 'Intelligence' | 'Platform'
  /** one sentence: what question this page answers */
  purpose: string
  /** the development phase that delivers the page's live data */
  phase: string
  /** what the page will show once its phase is built */
  shows: string[]
}

export const NAVIGATION: NavSection[] = [
  { path: '/', label: 'Command Centre', icon: DashboardOutlined, group: 'Operations', phase: 'Live now',
    purpose: 'What is happening across the terminal right now?',
    shows: ['Live KPIs', 'Terminal map with density and alerts', 'Live alerts', 'Platform status'] },
  { path: '/flow', label: 'Flight & Passenger Flow', icon: FlightTakeoffOutlined, group: 'Operations', phase: 'Live now',
    purpose: 'How are passengers moving between check-in, security and the gates?',
    shows: ['Flow between zones', 'Queue lengths and waiting times', 'Throughput by hour'] },
  { path: '/incidents', label: 'Incidents', icon: ReportProblemOutlined, group: 'Operations', phase: 'Live now',
    purpose: 'Which operational and technical incidents need attention, and who owns them?',
    shows: ['Incident queue by severity', 'Lifecycle from detected to closed', 'Evidence and root-cause analysis'] },
  { path: '/cameras', label: 'Live Cameras', icon: VideocamOutlined, group: 'Vision', phase: 'Live now',
    purpose: 'Is every camera streaming, and what does it see?',
    shows: ['Multi-camera wall', 'Per-camera FPS, latency and detections', 'Stream health'] },
  { path: '/spatial', label: '3D Spatial View', icon: ThreeDRotationOutlined, group: 'Vision', phase: 'Live now',
    purpose: 'Where are people and cameras in the terminal, in real-world coordinates?',
    shows: ['Interactive 3D terminal', 'Camera frustums', 'Positions, paths and density'] },
  { path: '/vision', label: 'Computer Vision', icon: ViewInArOutlined, group: 'Vision', phase: 'Live now',
    purpose: 'What is the detection and tracking pipeline finding, frame by frame?',
    shows: ['Bounding boxes and track IDs', 'Class filters', 'Confidence and trajectories'] },
  { path: '/reid', label: 'Re-ID Intelligence', icon: FingerprintOutlined, group: 'Vision', phase: 'Live now',
    purpose: 'How do anonymised tracks move between cameras?',
    shows: ['Cross-camera journeys by anonymised ID', 'Similarity and confidence', 'Camera-to-camera travel times'] },
  { path: '/copilot', label: 'AI Copilot', icon: ChatOutlined, group: 'Intelligence', phase: 'Live now',
    purpose: 'Ask about operations in plain language; answers cite the data they used.',
    shows: ['Grounded answers from platform tools', 'Observed data kept apart from AI interpretation'] },
  { path: '/analytics', label: 'Analytics', icon: AnalyticsOutlined, group: 'Intelligence', phase: 'Live now',
    purpose: 'How do density, queues and flow change over the day and week?',
    shows: ['Trends by zone', 'Peak periods', 'Comparisons between days'] },
  { path: '/models', label: 'Model Performance', icon: SpeedOutlined, group: 'Intelligence', phase: 'Live now',
    purpose: 'How fast and how accurate are the models on this hardware?',
    shows: ['FPS and latency by backend', 'Accuracy metrics', 'Measured benchmark history'] },
  { path: '/health', label: 'System Health', icon: MonitorHeartOutlined, group: 'Platform', phase: 'Live now',
    purpose: 'Is every platform component up, and what hardware is the pipeline using?',
    shows: ['Component status', 'Compute hardware', 'API response time'] },
  { path: '/security', label: 'Security & Privacy', icon: PolicyOutlined, group: 'Platform', phase: 'Live now',
    purpose: 'Who accessed what, and how is personal data protected?',
    shows: ['Audit log', 'Roles and access', 'Retention and anonymisation controls'] },
  { path: '/settings', label: 'Settings', icon: SettingsOutlined, group: 'Platform', phase: 'Live now',
    purpose: 'Cameras, zones, thresholds and inference backend.',
    shows: ['Camera registry', 'Zone thresholds', 'Backend selection'] },
]

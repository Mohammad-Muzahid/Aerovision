import Box from '@mui/material/Box'
import CameraOutdoorOutlined from '@mui/icons-material/CameraOutdoorOutlined'
import DirectionsWalkOutlined from '@mui/icons-material/DirectionsWalkOutlined'
import GroupsOutlined from '@mui/icons-material/GroupsOutlined'
import MemoryOutlined from '@mui/icons-material/MemoryOutlined'
import NotificationsNoneOutlined from '@mui/icons-material/NotificationsNoneOutlined'
import ReportProblemOutlined from '@mui/icons-material/ReportProblemOutlined'
import SpeedOutlined from '@mui/icons-material/SpeedOutlined'
import TimerOutlined from '@mui/icons-material/TimerOutlined'
import WarningAmberOutlined from '@mui/icons-material/WarningAmberOutlined'
import { ComponentList } from '../components/ComponentList'
import { EmptyState } from '../components/EmptyState'
import { HardwareSummary } from '../components/HardwareSummary'
import { KpiCard } from '../components/KpiCard'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PhaseBadge } from '../components/PhaseBadge'
import { TerminalMap } from '../components/TerminalMap'
import { PLANNED_CAMERAS } from '../config/terminal'

export function CommandCentre() {
  return (
    <>
      <PageHeader title="Command Centre" purpose="What is happening across the terminal right now." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' }, mb: 2 }}>
        <KpiCard label="Active cameras" icon={CameraOutdoorOutlined} value={null} phase="Phase 2"
          hint={`${PLANNED_CAMERAS.length} cameras planned in the simulated terminal`} />
        <KpiCard label="Passenger tracks" icon={DirectionsWalkOutlined} value={null} phase="Phase 1" hint="People tracked right now" />
        <KpiCard label="Passenger density" icon={GroupsOutlined} value={null} phase="Phase 2" hint="People per m², busiest zone" />
        <KpiCard label="High-risk zones" icon={WarningAmberOutlined} value={null} phase="Phase 2" hint="Zones above their density threshold" />
        <KpiCard label="Active incidents" icon={ReportProblemOutlined} value={null} phase="Phase 9" hint="Open, not yet resolved" />
        <KpiCard label="Processing latency" icon={TimerOutlined} value={null} phase="Phase 1" hint="Frame in to event out, average" />
        <KpiCard label="Pipeline FPS" icon={SpeedOutlined} value={null} phase="Phase 1" hint="Frames processed per second, all cameras" />
        <KpiCard label="GPU utilisation" icon={MemoryOutlined} value={null} phase="Phase 5" hint="Measured on the inference device" />
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(320px, 1fr)' } }}>
        <Panel title="Terminal overview" subtitle="Zones and camera positions · live density and alerts overlay from Phase 2"
          action={<PhaseBadge phase="Phase 2" />} flush>
          <TerminalMap />
        </Panel>
        <Box sx={{ display: 'grid', gap: 2, gridTemplateRows: 'auto 1fr', minWidth: 0 }}>
          <Panel title="Platform status" subtitle="Live from the API">
            <ComponentList />
          </Panel>
          <Panel title="Live alerts" action={<PhaseBadge phase="Phase 2" />}>
            <EmptyState icon={NotificationsNoneOutlined} title="No alerts"
              detail="Density, queue and camera alerts appear here once the vision pipeline produces events." />
          </Panel>
        </Box>
      </Box>
      <Box sx={{ mt: 2 }}>
        <Panel title="Compute" subtitle="Hardware detected by the API process">
          <HardwareSummary />
        </Panel>
      </Box>
    </>
  )
}

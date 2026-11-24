import Box from '@mui/material/Box'
import CameraOutdoorOutlined from '@mui/icons-material/CameraOutdoorOutlined'
import DirectionsWalkOutlined from '@mui/icons-material/DirectionsWalkOutlined'
import GroupsOutlined from '@mui/icons-material/GroupsOutlined'
import MemoryOutlined from '@mui/icons-material/MemoryOutlined'
import ReportProblemOutlined from '@mui/icons-material/ReportProblemOutlined'
import SpeedOutlined from '@mui/icons-material/SpeedOutlined'
import TimerOutlined from '@mui/icons-material/TimerOutlined'
import WarningAmberOutlined from '@mui/icons-material/WarningAmberOutlined'
import { ComponentList } from '../components/ComponentList'
import { HardwareSummary } from '../components/HardwareSummary'
import { KpiCard } from '../components/KpiCard'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PhaseBadge } from '../components/PhaseBadge'
import { TerminalMap } from '../components/TerminalMap'
import { PLANNED_CAMERAS } from '../config/terminal'
import { liveTotals, useCameras } from '../hooks/useCameras'
import { useAlerts, useZones, zoneTotals } from '../hooks/useZones'
import { AlertList } from '../components/AlertList'

export function CommandCentre() {
  const { cameras } = useCameras(2000)
  const t = liveTotals(cameras)
  const { zones } = useZones(2000)
  const z = zoneTotals(zones)
  const { active, recent } = useAlerts()
  return (
    <>
      <PageHeader title="Command Centre" purpose="What is happening across the terminal right now." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' }, mb: 2 }}>
        <KpiCard label="Active cameras" icon={CameraOutdoorOutlined} phase="Live Cameras"
          value={cameras.length ? `${t?.live ?? 0} / ${cameras.length}` : null}
          hint={cameras.length ? 'Live out of added' : `Add one on Live Cameras · ${PLANNED_CAMERAS.length} planned in the simulated terminal`} />
        <KpiCard label="People in view" icon={DirectionsWalkOutlined} value={t ? String(t.people) : null} phase="Live Cameras"
          hint={t ? `Plus ${t.luggage} luggage items, all live cameras` : 'Needs a live camera'} />
        <KpiCard label="Busiest zone" icon={GroupsOutlined} phase="Flow" unit="% full"
          value={z?.busiestPct != null ? String(z.busiestPct) : null}
          hint={z?.busiest ? `${z.busiest.name}: ${z.busiest.stats!.occupancy} of ${z.busiest.capacity} people` : 'Needs a live zone with a capacity'} />
        <KpiCard label="Zones over capacity" icon={WarningAmberOutlined} phase="Flow"
          value={z && z.withCapacity ? String(z.over) : null}
          hint={z && z.withCapacity ? `Of ${z.withCapacity} zones with a capacity set` : 'Needs a live zone with a capacity'} />
        <KpiCard label="Active incidents" icon={ReportProblemOutlined} value={null} phase="Phase 9" hint="Open, not yet resolved" />
        <KpiCard label="Capture to screen" icon={TimerOutlined} value={t?.delayMs != null ? t.delayMs.toFixed(0) : null} unit="ms" phase="Live Cameras"
          hint="Frame captured to annotated frame ready; mean of live cameras" />
        <KpiCard label="Pipeline FPS" icon={SpeedOutlined} value={t ? t.fps.toFixed(1) : null} phase="Live Cameras"
          hint="Frames processed per second, all cameras" />
        <KpiCard label="GPU utilisation" icon={MemoryOutlined} value={null} phase="Phase 5" hint="Measured on the inference device" />
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(320px, 1fr)' } }}>
        <Panel title="Terminal overview" subtitle="Planned layout of the simulated terminal · placing real cameras on it needs calibration (Phase 4)"
          action={<PhaseBadge phase="Phase 4" />} flush>
          <TerminalMap />
        </Panel>
        <Box sx={{ display: 'grid', gap: 2, gridTemplateRows: 'auto 1fr', minWidth: 0 }}>
          <Panel title="Platform status" subtitle="Live from the API">
            <ComponentList />
          </Panel>
          <Panel title="Live alerts" subtitle="Camera offline and zone capacity">
            <AlertList active={active} recent={recent} limit={4} />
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

import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import ExpandLessOutlined from '@mui/icons-material/ExpandLessOutlined'
import ExpandMoreOutlined from '@mui/icons-material/ExpandMoreOutlined'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { CameraWall } from '../components/CameraWall'
import { useLayout } from '../hooks/useLayout'
import { cameraTone } from '../components/cctv'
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
import { FloorMapView } from '../components/FloorMapView'
import { useFloorPlan } from '../hooks/useFloorPlan'
import { liveTotals, useCameras } from '../hooks/useCameras'
import { useAlerts, useZones, zoneTotals } from '../hooks/useZones'
import { AlertList } from '../components/AlertList'
import { api } from '../api/client'
import { usePolling } from '../hooks/usePolling'

type Section = 'cameras' | 'overview' | 'compute'
const TITLES: Record<Section, string> = { cameras: 'Live cameras', overview: 'Floor overview and key figures', compute: 'Compute' }
const DEFAULT = { order: ['cameras', 'overview', 'compute'] as Section[], collapsed: [] as Section[], size: 'M' as const }
const cols = (n: number) => `repeat(${n}, minmax(0, 1fr))`
const COLUMNS = { xs: cols(1), sm: cols(2), lg: cols(3), xl: cols(4) } // one tile size: up to four across on a wide screen

function SectionBar({ title, collapsed, onToggle }: { title: string; collapsed: boolean; onToggle: () => void }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: 1 }}>
      <Typography variant="overline" color="text.secondary" sx={{ letterSpacing: 1.5 }}>{title}</Typography>
      <Box sx={{ ml: 'auto', display: 'flex', alignItems: 'center', gap: 0.5 }}>
        <Tooltip title={collapsed ? 'Show' : 'Hide'}>
          <IconButton size="small" onClick={onToggle} aria-label={`${collapsed ? 'Show' : 'Hide'} ${title}`} aria-expanded={!collapsed}>
            {collapsed ? <ExpandMoreOutlined fontSize="small" /> : <ExpandLessOutlined fontSize="small" />}
          </IconButton>
        </Tooltip>
      </Box>
    </Box>
  )
}

export function CommandCentre() {
  const { cameras, refresh, loading, error } = useCameras(2000)
  const t = liveTotals(cameras)
  const { zones } = useZones(2000)
  const z = zoneTotals(zones)
  const { active, recent } = useAlerts()
  const gpu = usePolling((s) => api.gpu(s), 2000)
  const reid = usePolling((s) => api.reid(s), 3000)
  const spatial = usePolling((s) => api.spatial(s), 1000)
  const unique = reid.data?.state === 'running' ? reid.data.active_people : null
  const navigate = useNavigate()
  const plan = useFloorPlan()
  const open = (id: string) => navigate(`/vision?camera=${id}`)
  const { layout, toggle } = useLayout<Section>('aerovision.commandCentre.layout', DEFAULT)

  const content: Record<Section, ReactNode> = {
    cameras: <CameraWall cameras={cameras} refresh={refresh} loading={loading} error={error} columns={COLUMNS} />,
    overview: (
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(320px, 1fr)' } }}>
          <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
            <Panel title="Floor overview"
              subtitle={spatial.data?.cameras.length ? `Live positions from ${spatial.data.cameras.length} calibrated camera(s) · ${spatial.data.people.length} people on the floor`
                : 'Your floor plan · calibrate a camera in 3D Spatial View to place people on it'} flush>
              <FloorMapView plan={plan} live={spatial.data} cameraName={(id) => cameras.find((c) => c.id === id)?.name ?? id} onCamera={open}
                toneOf={(id) => cameraTone(cameras.find((c) => c.id === id))} />
            </Panel>
            {/* key figures fill the space under the map, beside the status and alerts column */}
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', md: 'repeat(4, minmax(0, 1fr))' } }}>
              <KpiCard label="Active cameras" icon={CameraOutdoorOutlined} phase="Cameras"
                value={cameras.length ? `${t?.live ?? 0} / ${cameras.length}` : null}
                hint={cameras.length ? 'Live out of added' : 'Add one with the Add camera tile'} />
              <KpiCard label="People in view" icon={DirectionsWalkOutlined} value={t ? String(t.people) : null} phase="Cameras"
                hint={t ? `${unique != null ? `${unique} unique after Re-ID · ` : ''}plus ${t.luggage} luggage items` : 'Needs a live camera'} />
              <KpiCard label="Busiest zone" icon={GroupsOutlined} phase="Flow" unit={z?.busiestPct != null ? '% full' : 'people'}
                value={z ? String(z.busiestPct ?? z.busiest.stats!.occupancy) : null}
                hint={z ? `${z.busiest.name}${z.busiest.capacity ? `: ${z.busiest.stats!.occupancy} of ${z.busiest.capacity} people` : ' · no capacity set'}`
                  : zones.length ? 'Zone cameras are not live' : 'Draw a zone on Computer Vision'} />
              <KpiCard label="Zones over capacity" icon={WarningAmberOutlined} phase="Flow"
                value={z && z.withCapacity ? String(z.over) : null}
                hint={z && z.withCapacity ? `Of ${z.withCapacity} live zones with a capacity`
                  : zones.length ? 'Set a capacity on a live zone' : 'Draw a zone with a capacity on Computer Vision'} />
              <KpiCard label="Active alerts" icon={ReportProblemOutlined} value={String(active.length)}
                hint={active.length ? `${active.filter((a) => a.severity === 'critical').length} critical · see Live alerts` : 'No camera offline or zone over capacity'} />
              <KpiCard label="Capture to screen" icon={TimerOutlined} value={t?.delayMs != null ? t.delayMs.toFixed(0) : null} unit="ms" phase="Cameras"
                hint="Frame captured to annotated frame ready; mean of live cameras" />
              <KpiCard label="Pipeline FPS" icon={SpeedOutlined} value={t ? t.fps.toFixed(1) : null} phase="Cameras"
                hint="Frames processed per second, all cameras" />
              <KpiCard label="GPU utilisation" icon={MemoryOutlined} unit="%"
                value={gpu.data?.available && gpu.data.utilisation_pct != null ? gpu.data.utilisation_pct.toFixed(0) : null}
                hint={gpu.data?.available
                  ? `Whole GPU incl. display${gpu.data.memory_in_use_bytes != null ? ` · ${(gpu.data.memory_in_use_bytes / 1e9).toFixed(1)} GB in use` : ''}`
                  : gpu.error ?? (gpu.data ? 'Not readable on this machine' : 'Reading…')} />
            </Box>
          </Box>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateRows: 'auto 1fr', minWidth: 0 }}>
            <Panel title="Platform status" subtitle="Live from the API">
              <ComponentList />
            </Panel>
            <Panel title="Live alerts" subtitle="Camera offline and zone capacity">
              <AlertList active={active} recent={recent} limit={4} />
            </Panel>
          </Box>
        </Box>
    ),
    compute: (
      <Panel title="Compute" subtitle="Hardware detected by the API process">
          <HardwareSummary />
        </Panel>
    ),
  }

  return (
    <>
      <PageHeader title="Command Centre" purpose="What is happening across your floor right now." />
      <Box sx={{ display: 'grid', gap: 3 }}>
        {DEFAULT.order.map((sec) => {
          const collapsed = layout.collapsed.includes(sec)
          return (
            <Box key={sec} component="section" aria-label={TITLES[sec]}>
              <SectionBar title={TITLES[sec]} collapsed={collapsed} onToggle={() => toggle(sec)} />
              {!collapsed && content[sec]}
            </Box>
          )
        })}
      </Box>
    </>
  )
}

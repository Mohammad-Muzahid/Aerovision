import Box from '@mui/material/Box'
import { ComponentList } from '../components/ComponentList'
import { EdgeLink } from '../components/EdgeLink'
import { HardwareSummary } from '../components/HardwareSummary'
import { KpiCard } from '../components/KpiCard'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useSystemStatus } from '../hooks/systemStatusContext'
import CheckCircleOutline from '@mui/icons-material/CheckCircleOutlined'
import TimerOutlined from '@mui/icons-material/TimerOutlined'
import UpdateOutlined from '@mui/icons-material/UpdateOutlined'

export function SystemHealth() {
  const { health, components } = useSystemStatus()
  const list = components.data ?? []
  const healthy = list.filter((c) => c.state === 'healthy').length
  return (
    <>
      <PageHeader title="System Health" purpose="Is every platform component up, and what hardware is the pipeline using?" />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', mb: 2 }}>
        <KpiCard label="Components healthy" icon={CheckCircleOutline}
          value={components.data ? `${healthy} / ${list.length}` : null} hint="Others are not connected yet or need attention" />
        <KpiCard label="API response time" icon={TimerOutlined} value={health.ms !== null ? String(Math.round(health.ms)) : null}
          unit="ms" hint="Measured by this browser, GET /health" />
        <KpiCard label="API version" icon={UpdateOutlined} value={health.data?.version ?? null}
          hint={health.updatedAt ? `Checked ${health.updatedAt.toLocaleTimeString('en-GB')}` : 'Checking…'} />
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '1fr 1fr' } }}>
        <Panel title="Components" subtitle="GET /api/v1/system/status, every 10 s"><ComponentList showDetail /></Panel>
        <Panel title="Compute hardware" subtitle="GET /api/v1/system/hardware"><HardwareSummary /></Panel>
        <Panel title="Edge link" subtitle="Events between edge nodes and the site · GET /api/v1/edge, every 5 s"><EdgeLink /></Panel>
      </Box>
    </>
  )
}

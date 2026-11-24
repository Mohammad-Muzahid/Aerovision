import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import CheckOutlined from '@mui/icons-material/CheckOutlined'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { PhaseBadge } from '../components/PhaseBadge'
import type { NavSection } from '../config/navigation'
import { tokens } from '../theme/tokens'

/** A section whose data a later phase delivers: states its purpose and what it will show, never fake data. */
export function PlannedPage({ section }: { section: NavSection }) {
  return (
    <>
      <PageHeader title={section.label} purpose={section.purpose} action={<PhaseBadge phase={section.phase} />} />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(300px, 1fr)' } }}>
        <Panel title="Live view">
          <EmptyState icon={section.icon} title="Not connected yet" detail={`This view fills with live data in ${section.phase}.`} />
        </Panel>
        <Panel title="What this page will show">
          <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0, display: 'grid', gap: 1.25 }}>
            {section.shows.map((s) => (
              <Box component="li" key={s} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
                <CheckOutlined sx={{ fontSize: 16, color: tokens.accent, mt: 0.25 }} />
                <Typography>{s}</Typography>
              </Box>
            ))}
          </Box>
        </Panel>
      </Box>
    </>
  )
}

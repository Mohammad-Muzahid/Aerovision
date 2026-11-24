import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { NavLink } from 'react-router-dom'
import { NAVIGATION, type NavSection } from '../config/navigation'
import { tokens } from '../theme/tokens'

const GROUPS: NavSection['group'][] = ['Operations', 'Vision', 'Intelligence', 'Platform']

export const SIDEBAR_WIDTH = 248

export function Sidebar() {
  return (
    <Box component="nav" aria-label="Main" sx={{ width: SIDEBAR_WIDTH, flexShrink: 0, borderRight: 1, borderColor: 'divider',
      bgcolor: tokens.surface, display: 'flex', flexDirection: 'column', height: '100vh', position: 'sticky', top: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, px: 2.25, height: 60, borderBottom: 1, borderColor: 'divider' }}>
        <Box component="img" src="/favicon.svg" alt="" sx={{ width: 26, height: 26 }} />
        <Box>
          <Typography sx={{ fontWeight: 700, fontSize: 14, letterSpacing: '0.02em' }}>AeroVision 3D</Typography>
          <Typography sx={{ fontSize: 10.5, color: tokens.textFaint, letterSpacing: '0.06em' }}>AIRPORT VISION PLATFORM</Typography>
        </Box>
      </Box>
      <Box sx={{ flex: 1, overflowY: 'auto', py: 1.5 }}>
        {GROUPS.map((g) => (
          <Box key={g} sx={{ mb: 1.5 }}>
            <Typography variant="overline" sx={{ px: 2.25, color: tokens.textFaint, display: 'block' }}>{g}</Typography>
            {NAVIGATION.filter((n) => n.group === g).map(({ path, label, icon: Icon }) => (
              <Box key={path} component={NavLink} to={path} end={path === '/'}
                sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mx: 1, px: 1.25, py: 0.85, borderRadius: 1,
                  color: tokens.textMuted, textDecoration: 'none', fontSize: 13, fontWeight: 500, position: 'relative',
                  '&:hover': { bgcolor: 'rgba(148,163,184,0.06)', color: tokens.text },
                  '&.active': { bgcolor: tokens.accentSoft, color: tokens.text,
                    '&::before': { content: '""', position: 'absolute', left: -8, top: 8, bottom: 8, width: 3, borderRadius: 2, bgcolor: tokens.accent } },
                  '&.active svg': { color: tokens.accent } }}>
                <Icon sx={{ fontSize: 18 }} />
                {label}
              </Box>
            ))}
          </Box>
        ))}
      </Box>
      <Box sx={{ px: 2.25, py: 1.5, borderTop: 1, borderColor: 'divider' }}>
        <Typography sx={{ fontSize: 10.5, color: tokens.textFaint, lineHeight: 1.5 }}>
          Independent portfolio prototype · synthetic data only
        </Typography>
      </Box>
    </Box>
  )
}

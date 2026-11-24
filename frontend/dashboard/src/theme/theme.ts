import { createTheme } from '@mui/material/styles'
import { tokens } from './tokens'

export const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: tokens.accent },
    success: { main: tokens.status.healthy },
    warning: { main: tokens.status.warning },
    error: { main: tokens.status.critical },
    background: { default: tokens.bg, paper: tokens.surface },
    text: { primary: tokens.text, secondary: tokens.textMuted },
    divider: tokens.border,
  },
  shape: { borderRadius: tokens.radius },
  typography: {
    fontFamily: tokens.fontSans,
    fontSize: 13,
    h1: { fontSize: 22, fontWeight: 600, letterSpacing: '-0.01em' },
    h2: { fontSize: 15, fontWeight: 600 },
    h3: { fontSize: 13, fontWeight: 600 },
    overline: { fontSize: 11, fontWeight: 600, letterSpacing: '0.08em', lineHeight: 1.6 },
    caption: { fontSize: 12 },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: { backgroundColor: tokens.bg, fontFeatureSettings: '"tnum" 1, "cv11" 1' },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0 },
      styleOverrides: { root: { backgroundImage: 'none', border: `1px solid ${tokens.border}` } },
    },
    MuiChip: { styleOverrides: { root: { fontWeight: 600, borderRadius: 6 } } },
    MuiTooltip: { defaultProps: { arrow: true } },
  },
})

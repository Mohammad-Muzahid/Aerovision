// Design tokens: the single source of colour, spacing and type. Restrained by intent: one accent colour,
// status colours reserved for status, no glow.
export const tokens = {
  bg: '#0A101C',
  surface: '#101828',
  surfaceRaised: '#141F33',
  border: 'rgba(148, 163, 184, 0.14)',
  borderStrong: 'rgba(148, 163, 184, 0.24)',
  text: '#E6EDF5',
  textMuted: '#8EA0B8',
  textFaint: '#5E6F87',
  accent: '#38BDF8',
  accentSoft: 'rgba(56, 189, 248, 0.12)',
  status: {
    healthy: '#22C55E',
    warning: '#F59E0B',
    critical: '#EF4444',
    info: '#38BDF8',
    idle: '#64748B',
  },
  radius: 8,
  fontSans: '"Inter", system-ui, -apple-system, "Segoe UI", sans-serif',
  fontMono: '"JetBrains Mono", ui-monospace, Menlo, monospace',
} as const

import { CCTV_PATH, type CameraTone, TONE_COLOUR } from './cctv'
import { tokens } from '../theme/tokens'

/** The icon as an HTML element (3D labels, legends). */
export function CctvIcon({ tone, size = 18, title }: { tone: CameraTone; size?: number; title?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" role={title ? 'img' : undefined} aria-label={title} aria-hidden={title ? undefined : true}
      style={{ display: 'block', flexShrink: 0 }}>
      {title && <title>{title}</title>}
      <path d={CCTV_PATH} fill={TONE_COLOUR[tone]} />
    </svg>
  )
}

/** The icon inside an SVG map, centred on (0, 0), turned to face `heading` degrees (0 = right, 90 = down). */
export function CctvGlyph({ tone, heading = 0, scale = 1 }: { tone: CameraTone; heading?: number; scale?: number }) {
  const h = ((heading % 360) + 360) % 360
  const flip = h > 90 && h < 270 ? -1 : 1 // keep the mount above the body when the camera faces left
  return (
    <g transform={`rotate(${h}) scale(${scale} ${scale * flip}) translate(-12 -10)`}>
      <circle cx="12" cy="10" r="12.5" fill={tokens.surfaceRaised} stroke={TONE_COLOUR[tone]} strokeWidth="1.2" strokeOpacity="0.6" />
      <path d={CCTV_PATH} fill={TONE_COLOUR[tone]} />
    </g>
  )
}

import { Html, Line, OrbitControls } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { useEffect, useMemo } from 'react'
import * as THREE from 'three'
import type { Spatial } from '../api/types'
import { PLANNED_CAMERAS, UNITS_PER_METRE as U, ZONES } from '../config/terminal'
import { tokens } from '../theme/tokens'
import { CctvIcon } from './CctvIcon'
import { cameraPose, type CameraTone, TONE_LABEL } from './cctv'

export type View = 'perspective' | 'top'
const W = 200
const H = 104
// floor metres (x right, y down the map) → scene (x right, z towards the viewer), centred on the terminal
const at = (x: number, y: number, h = 0): [number, number, number] => [x - W / 2, h, y - H / 2]

function ViewSetter({ view }: { view: View }) {
  const { camera } = useThree()
  useEffect(() => {
    if (view === 'top') camera.position.set(0, 170, 0.01)
    else camera.position.set(-40, 90, 120)
    camera.lookAt(0, 0, 0)
  }, [view, camera])
  return null
}

function Coverage({ points, label, tone, onOpen }: { points: [number, number][]; label: string; tone: CameraTone; onOpen?: () => void }) {
  const pose = cameraPose(points)
  const geometry = useMemo(() => {
    const shape = new THREE.Shape(points.map(([x, y]) => new THREE.Vector2(x - W / 2, -(y - H / 2))))
    return new THREE.ShapeGeometry(shape)
  }, [points])
  const cx = points.reduce((a, p) => a + p[0], 0) / points.length
  const cy = points.reduce((a, p) => a + p[1], 0) / points.length
  return (
    <group>
      <mesh geometry={geometry} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.06, 0]}>
        <meshBasicMaterial color={tokens.accent} transparent opacity={0.12} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      <Line points={[...points, points[0]].map(([x, y]) => at(x, y, 0.08))} color={tokens.accent} lineWidth={1} dashed dashSize={1} gapSize={1} />
      <Html position={at(cx, cy, 0.5)} center>
        <button type="button" onClick={onOpen} disabled={!onOpen} title={onOpen ? `Open ${label}` : undefined}
          style={{ color: tokens.accent, fontSize: 11, fontFamily: tokens.fontMono, whiteSpace: 'nowrap', cursor: onOpen ? 'pointer' : 'default',
            background: 'rgba(10,16,28,0.75)', border: `1px solid ${tokens.accent}`, borderRadius: 4, padding: '2px 6px' }}>
          {label}{onOpen ? ' ↗' : ''}
        </button>
      </Html>
      {pose && (
        <Html position={at(pose.x, pose.y, 4)} center>
          <button type="button" onClick={onOpen} disabled={!onOpen} title={`${label} · ${TONE_LABEL[tone].toLowerCase()}`}
            style={{ all: 'unset', cursor: onOpen ? 'pointer' : 'default', display: 'block', padding: 3, borderRadius: 6, background: 'rgba(10,16,28,0.8)' }}>
            <CctvIcon tone={tone} size={22} />
          </button>
        </Html>
      )}
    </group>
  )
}

/** The simulated terminal in 3D with live data: camera coverage, people, trails and density. */
export function SpatialScene({ data, view, showDensity, cameraName, onCamera, toneOf }: {
  data: Spatial | null; view: View; showDensity: boolean; cameraName: (id: string) => string; onCamera?: (id: string) => void
  toneOf?: (id: string) => CameraTone
}) {
  const maxDensity = Math.max(1, ...(data?.density.map((d) => d.person_seconds) ?? [1]))
  return (
    <Canvas camera={{ fov: 45, near: 0.5, far: 1000, position: [-40, 90, 120] }} dpr={[1, 2]}
      style={{ background: tokens.bg }} aria-label="3D view of the terminal">
      <ViewSetter view={view} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[60, 120, 40]} intensity={0.8} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <planeGeometry args={[W, H]} />
        <meshStandardMaterial color={tokens.surface} />
      </mesh>
      <gridHelper args={[W, W / 10, '#1e2a3f', '#16213a']} position={[0, 0, 0]} scale={[1, 1, H / W]} />
      {ZONES.map((z) => {
        const x = z.x / U, y = z.y / U, w = z.w / U, h = z.h / U
        return (
          <group key={z.id}>
            <mesh position={at(x + w / 2, y + h / 2, 0.1)}>
              <boxGeometry args={[w, 0.2, h]} />
              <meshStandardMaterial color="#132036" transparent opacity={0.9} />
            </mesh>
            <Line points={[at(x, y, 1.2), at(x + w, y, 1.2), at(x + w, y + h, 1.2), at(x, y + h, 1.2), at(x, y, 1.2)]}
              color="#3b4a63" lineWidth={1} />
            <Html position={at(x + 2, y + 3, 1.5)} style={{ pointerEvents: 'none' }}>
              <span style={{ color: tokens.textMuted, fontSize: 11, whiteSpace: 'nowrap', fontFamily: tokens.fontSans }}>{z.name}</span>
            </Html>
          </group>
        )
      })}
      {PLANNED_CAMERAS.map((c) => (
        <Html key={c.id} position={at(c.x / U, c.y / U, 4)} center>
          <span title={`${c.id} · planned position in the simulated terminal, not a real camera`} style={{ display: 'block', opacity: 0.85 }}>
            <CctvIcon tone="planned" size={18} />
          </span>
        </Html>
      ))}
      {data?.cameras.map((c) => c.coverage.length > 2 && (
        <Coverage key={c.camera_id} points={c.coverage} label={cameraName(c.camera_id)} tone={toneOf?.(c.camera_id) ?? 'live'} onOpen={onCamera ? () => onCamera(c.camera_id) : undefined} />
      ))}
      {showDensity && data?.density.map((d) => {
        const f = d.person_seconds / maxDensity
        return (
          <mesh key={`${d.col}-${d.row}`} position={at((d.col + 0.5) * data.cell, (d.row + 0.5) * data.cell, 0.15 + f * 1.5)}>
            <boxGeometry args={[data.cell * 0.92, 0.3 + f * 3, data.cell * 0.92]} />
            <meshStandardMaterial color={tokens.status.warning} transparent opacity={0.15 + 0.5 * f} depthWrite={false} />
          </mesh>
        )
      })}
      {data?.people.map((p) => (
        <group key={p.id}>
          {p.trail.length > 1 && <Line points={p.trail.map(([x, y]) => at(x, y, 0.12))} color={tokens.accent} lineWidth={2} transparent opacity={0.6} />}
          <mesh position={at(p.x, p.y, 0.1)} rotation={[-Math.PI / 2, 0, 0]}>
            <circleGeometry args={[1.4, 24]} />
            <meshBasicMaterial color={tokens.accent} transparent opacity={0.35} depthWrite={false} />
          </mesh>
          <mesh position={at(p.x, p.y, 0.9)}>
            <capsuleGeometry args={[0.35, 1.1, 4, 12]} />
            <meshStandardMaterial color={tokens.accent} emissive={tokens.accent} emissiveIntensity={0.25} />
          </mesh>
          <Html position={at(p.x, p.y, 2.3)} center style={{ pointerEvents: 'none' }}>
            <span style={{ color: tokens.text, fontSize: 11, fontFamily: tokens.fontMono, whiteSpace: 'nowrap',
              background: 'rgba(10,16,28,0.75)', padding: '1px 4px', borderRadius: 3 }}>{p.id.includes(':') ? '' : p.id}</span>
          </Html>
        </group>
      ))}
      <OrbitControls makeDefault target={[0, 0, 0]} maxPolarAngle={Math.PI / 2.05} minDistance={15} maxDistance={320} />
    </Canvas>
  )
}

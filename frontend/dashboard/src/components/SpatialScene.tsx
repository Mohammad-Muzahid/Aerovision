import { Html, Line, OrbitControls } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { useEffect, useMemo } from 'react'
import * as THREE from 'three'
import type { Spatial } from '../api/types'
import { TERMINAL_PLAN, type FloorPlan } from '../config/floorPlan'
import { tokens } from '../theme/tokens'
import { CctvIcon } from './CctvIcon'
import { type CameraTone, placeCameras, TONE_COLOUR, TONE_LABEL } from './cctv'

export type View = 'perspective' | 'top'
type At = (x: number, y: number, h?: number) => [number, number, number]
// floor metres (x right, y down the map) → scene (x right, z towards the viewer), centred on the floor
const placer = (W: number, H: number): At => (x, y, h = 0) => [x - W / 2, h, y - H / 2]
const ROOM_HEIGHT = 2.6 // metres: walls drawn around your room

function ViewSetter({ view, size }: { view: View; size: number }) {
  const { camera } = useThree()
  useEffect(() => {
    const k = size / 200 // the camera stands as far back for a room as for the terminal, in proportion
    if (view === 'top') camera.position.set(0, 170 * k, 0.01)
    else camera.position.set(-40 * k, 90 * k, 120 * k)
    camera.lookAt(0, 0, 0)
  }, [view, camera, size])
  return null
}

function Coverage({ points, W, H, at }: { points: [number, number][]; W: number; H: number; at: At }) {
  const geometry = useMemo(() => {
    const shape = new THREE.Shape(points.map(([x, y]) => new THREE.Vector2(x - W / 2, -(y - H / 2))))
    return new THREE.ShapeGeometry(shape)
  }, [points, W, H])
  return (
    <group>
      <mesh geometry={geometry} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.06, 0]}>
        <meshBasicMaterial color={tokens.accent} transparent opacity={0.12} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      <Line points={[...points, points[0]].map(([x, y]) => at(x, y, 0.08))} color={tokens.accent} lineWidth={1} dashed dashSize={1} gapSize={1} />
    </group>
  )
}

/** The simulated terminal in 3D with live data: camera coverage, people, trails and density. */
export function SpatialScene({ data, view, showDensity, cameraName, onCamera, toneOf, plan = TERMINAL_PLAN }: {
  data: Spatial | null; view: View; showDensity: boolean; cameraName: (id: string) => string; onCamera?: (id: string) => void
  toneOf?: (id: string) => CameraTone; plan?: FloorPlan
}) {
  const W = plan.width, H = plan.height, U = plan.U
  const room = plan.kind === 'room'
  const at = placer(W, H)
  const size = Math.max(W, H * 1.9)
  const iconHeight = room ? ROOM_HEIGHT : 4
  const maxDensity = Math.max(1, ...(data?.density.map((d) => d.person_seconds) ?? [1]))
  return (
    <Canvas key={plan.kind} camera={{ fov: 45, near: room ? 0.05 : 0.5, far: 1000, position: [-40, 90, 120] }} dpr={[1, 2]}
      style={{ background: tokens.bg, isolation: 'isolate' }} aria-label={room ? '3D view of your room' : '3D view of the terminal'}>
      <ViewSetter view={view} size={size} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[60, 120, 40]} intensity={0.8} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <planeGeometry args={[W, H]} />
        <meshStandardMaterial color={tokens.surface} />
      </mesh>
      <gridHelper args={[W, W / plan.grid, '#2a3a55', '#1b2740']} position={[0, 0.01, 0]} scale={[1, 1, H / W]} />
      {room && (
        // four walls as outlines, so the room reads as a room without hiding what is inside
        [[0, 0], [W, 0], [W, H], [0, H]].map(([x, y], i, all) => {
          const [nx, ny] = all[(i + 1) % all.length]
          return <Line key={i} points={[at(x, y), at(x, y, ROOM_HEIGHT), at(nx, ny, ROOM_HEIGHT), at(nx, ny)]} color="#3b4a63" lineWidth={1} />
        })
      )}
      {!room && plan.zones.map((z) => {
        const x = z.x / U, y = z.y / U, w = z.w / U, h = z.h / U
        return (
          <group key={z.id}>
            <mesh position={at(x + w / 2, y + h / 2, 0.1)}>
              <boxGeometry args={[w, 0.2, h]} />
              <meshStandardMaterial color="#132036" transparent opacity={0.9} />
            </mesh>
            <Line points={[at(x, y, 1.2), at(x + w, y, 1.2), at(x + w, y + h, 1.2), at(x, y + h, 1.2), at(x, y, 1.2)]}
              color="#3b4a63" lineWidth={1} />
            <Html zIndexRange={[20, 0]} position={at(x + 2, y + 3, 1.5)} style={{ pointerEvents: 'none' }}>
              <span style={{ color: tokens.textMuted, fontSize: 11, whiteSpace: 'nowrap', fontFamily: tokens.fontSans }}>{z.name}</span>
            </Html>
          </group>
        )
      })}
      {data?.cameras.map((c) => c.coverage.length > 2 && <Coverage key={c.camera_id} points={c.coverage} W={W} H={H} at={at} />)}
      {/* one icon per camera position: a calibrated camera takes over the nearest planned one and shows its status colour */}
      {placeCameras(plan.planned, data?.cameras ?? [], U, cameraName, room ? [W, H] : undefined).map((c) => {
        const tone: CameraTone = c.real ? (toneOf?.(c.real) ?? 'live') : 'planned'
        const open = c.real && onCamera ? () => onCamera(c.real!) : undefined
        return (
          <Html key={c.key} position={at(c.x, c.y, iconHeight)} center zIndexRange={[20, 0]}>
            <button type="button" onClick={open} disabled={!open}
              title={c.real ? `${c.label} · ${TONE_LABEL[tone].toLowerCase()}${open ? ' · click to open' : ''}` : `${c.key} · planned position in the simulated terminal, not a real camera`}
              style={{ all: 'unset', cursor: open ? 'pointer' : 'default', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 2 }}>
              {c.real && (
                <span style={{ color: tokens.text, fontSize: 11, fontFamily: tokens.fontMono, whiteSpace: 'nowrap', background: 'rgba(10,16,28,0.8)',
                  border: `1px solid ${TONE_COLOUR[tone]}`, borderRadius: 4, padding: '1px 6px' }}>{c.label}{open ? ' ↗' : ''}</span>
              )}
              <span style={{ display: 'block', padding: 2, borderRadius: 6, background: c.real ? 'rgba(10,16,28,0.8)' : 'transparent', opacity: c.real ? 1 : 0.85 }}>
                <CctvIcon tone={tone} size={c.real ? 22 : 18} />
              </span>
            </button>
          </Html>
        )
      })}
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
          <Html position={at(p.x, p.y, 2.3)} center zIndexRange={[20, 0]} style={{ pointerEvents: 'none' }}>
            <span style={{ color: tokens.text, fontSize: 11, fontFamily: tokens.fontMono, whiteSpace: 'nowrap',
              background: 'rgba(10,16,28,0.75)', padding: '1px 4px', borderRadius: 3 }}>{p.id.includes(':') ? '' : p.id}</span>
          </Html>
        </group>
      ))}
      <OrbitControls makeDefault target={[0, 0, 0]} maxPolarAngle={Math.PI / 2.05} minDistance={15} maxDistance={320} />
    </Canvas>
  )
}

import { Html, Line, OrbitControls } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { useEffect, useMemo, useState } from 'react'
import * as THREE from 'three'
import type { Spatial } from '../api/types'
import { type FloorPlan, solidWalls } from '../config/floorPlan'
import { tokens } from '../theme/tokens'
import { DOOR_COLOUR } from './FloorMapView'
import { type CameraTone, placeCameras, TONE_COLOUR, TONE_LABEL } from './cctv'

export type View = 'perspective' | 'top'
type At = (x: number, y: number, h?: number) => [number, number, number]
// floor metres (x right, y down the map) → scene (x right, z towards the viewer), centred on the floor
const placer = (W: number, H: number): At => (x, y, h = 0) => [x - W / 2, h, y - H / 2]
const LABEL_Z: [number, number] = [20, 0]
const ROOM_HEIGHT = 2.6 // metres: wall height
const WALL_THICKNESS = 0.12
const DOOR_HEIGHT = 2.1 // metres: the wall continues above a door

/** A see-through wall panel from (x1, y1) to (x2, y2), between heights h0 and h1. */
function WallPanel({ a, b, h0, h1, at, opacity }: { a: [number, number]; b: [number, number]; h0: number; h1: number; at: At; opacity: number }) {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1])
  if (len < 0.05) return null
  return (
    <mesh position={at((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (h0 + h1) / 2)} rotation={[0, -Math.atan2(b[1] - a[1], b[0] - a[0]), 0]}>
      <boxGeometry args={[len, h1 - h0, WALL_THICKNESS]} />
      <meshStandardMaterial color="#5b6f8f" transparent opacity={opacity} depthWrite={false} />
    </mesh>
  )
}

/**
 * A CCTV camera fixed to its wall: wall plate, arm and body tilted down, facing `heading` (0 = right on the map,
 * 90 = down). It is a solid model, so walls hide it from the far side. `scale` enlarges it on big floors.
 */
function CameraModel({ position, heading, colour, scale, onClick, title }: {
  position: [number, number, number]; heading: number; colour: string; scale: number; onClick?: () => void; title: string
}) {
  const pointer = (on: boolean) => () => { if (onClick) document.body.style.cursor = on ? 'pointer' : '' }
  return (
    <group position={position} rotation={[0, (-heading * Math.PI) / 180, 0]} scale={scale}
      onClick={onClick ? (e) => { e.stopPropagation(); onClick() } : undefined} onPointerOver={pointer(true)} onPointerOut={pointer(false)}
      userData={{ title }}>
      <mesh position={[0.015, 0, 0]}><boxGeometry args={[0.03, 0.18, 0.14]} /><meshStandardMaterial color="#1f2937" /></mesh>
      <mesh position={[0.08, -0.01, 0]}><boxGeometry args={[0.12, 0.035, 0.035]} /><meshStandardMaterial color="#374151" /></mesh>
      <group position={[0.14, -0.05, 0]} rotation={[0, 0, -0.3]}>
        <mesh position={[0.15, 0, 0]}><boxGeometry args={[0.32, 0.11, 0.12]} /><meshStandardMaterial color={colour} /></mesh>
        <mesh position={[0.32, 0, 0]} rotation={[0, 0, Math.PI / 2]}><cylinderGeometry args={[0.04, 0.045, 0.03, 20]} /><meshStandardMaterial color="#0b1220" /></mesh>
        <mesh position={[0.17, 0.065, 0]}><boxGeometry args={[0.38, 0.015, 0.15]} /><meshStandardMaterial color={colour} /></mesh>
      </group>
    </group>
  )
}

function ViewSetter({ view, size }: { view: View; size: number }) {
  const { camera } = useThree()
  useEffect(() => {
    const k = size / 200 // the camera stands back in proportion to the floor
    // far enough back that the whole floor fits the view (45° field of view)
    if (view === 'top') camera.position.set(0, 260 * k, 0.01)
    else camera.position.set(-55 * k, 140 * k, 190 * k)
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

/** A name painted flat on the floor (a canvas texture: no fonts to download, no extra DOM). */
function FloorLabel({ text, position, width }: { text: string; position: [number, number, number]; width: number }) {
  const texture = useMemo(() => {
    const c = document.createElement('canvas')
    c.width = 512
    c.height = 96
    const g = c.getContext('2d')
    if (g) {
      g.font = `600 56px ${tokens.fontSans}`
      g.fillStyle = tokens.textMuted
      g.textAlign = 'center'
      g.textBaseline = 'middle'
      g.fillText(text, 256, 48, 500)
    }
    const t = new THREE.CanvasTexture(c)
    t.anisotropy = 4
    return t
  }, [text])
  useEffect(() => () => texture.dispose(), [texture])
  return (
    <mesh position={position} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[width, width * (96 / 512)]} />
      <meshBasicMaterial map={texture} transparent depthWrite={false} />
    </mesh>
  )
}

/** Your floor plan in 3D with live data: rooms, walls, cameras, coverage, people, trails and density. */
export function SpatialScene({ data, view, showDensity, cameraName, onCamera, toneOf, plan }: {
  data: Spatial | null; view: View; showDensity: boolean; cameraName: (id: string) => string; onCamera?: (id: string) => void
  toneOf?: (id: string) => CameraTone; plan: FloorPlan
}) {
  const W = plan.width, H = plan.height
  const at = placer(W, H)
  const size = Math.max(W, H * 1.9)
  const iconHeight = ROOM_HEIGHT - 0.25
  const camScale = Math.max(1.5, size / 15) // a real camera is ~30 cm: enlarged so it reads at floor scale
  const walls = useMemo(() => solidWalls(plan), [plan])
  const maxDensity = Math.max(1, ...(data?.density.map((d) => d.person_seconds) ?? [1]))
  // HTML labels wait until the canvas is set up: drei rebuilds a label made earlier, and the rebuilt one stays empty
  const [ready, setReady] = useState(false)
  return (
    <Canvas onCreated={() => setReady(true)} camera={{ fov: 45, near: 0.05, far: 1000, position: [-40, 90, 120] }} dpr={[1, 2]}
      style={{ background: tokens.bg, isolation: 'isolate' }} aria-label="3D view of your floor plan">
      <ViewSetter view={view} size={size} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[60, 120, 40]} intensity={0.8} />
      {plan.rooms.map((r) => (
        <group key={r.id}>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={at(r.x + r.width / 2, r.y + r.depth / 2, -0.02)}>
            <planeGeometry args={[r.width, r.depth]} />
            <meshStandardMaterial color={tokens.surface} />
          </mesh>
          <FloorLabel text={r.name} position={at(r.x + r.width / 2, r.y + r.depth / 2, 0.03)} width={Math.min(r.width * 0.8, 3)} />
        </group>
      ))}
      {/* grid over the floor only, one line per grid step */}
      <lineSegments position={[0, 0.01, 0]}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[new Float32Array([
            ...Array.from({ length: Math.floor(W / plan.grid) + 1 }, (_, i) => [...at(i * plan.grid, 0), ...at(i * plan.grid, H)]).flat(),
            ...Array.from({ length: Math.floor(H / plan.grid) + 1 }, (_, i) => [...at(0, i * plan.grid), ...at(W, i * plan.grid)]).flat(),
          ]), 3]} />
        </bufferGeometry>
        <lineBasicMaterial color="#22324d" />
      </lineSegments>
      {/* every room side and every wall you drew, as see-through panels with a gap at each door */}
      {walls.map(([a, b], i) => <WallPanel key={`w${i}`} a={a} b={b} h0={0} h1={ROOM_HEIGHT} at={at} opacity={0.45} />)}
      {plan.doors.map((d, i) => (
        <group key={`d${i}`}>
          <WallPanel a={[d.x1, d.y1]} b={[d.x2, d.y2]} h0={DOOR_HEIGHT} h1={ROOM_HEIGHT} at={at} opacity={0.45} />
          <Line points={[at(d.x1, d.y1), at(d.x1, d.y1, DOOR_HEIGHT), at(d.x2, d.y2, DOOR_HEIGHT), at(d.x2, d.y2)]} color={DOOR_COLOUR} lineWidth={2} />
        </group>
      ))}
      {data?.cameras.map((c) => c.coverage.length > 2 && <Coverage key={c.camera_id} points={c.coverage} W={W} H={H} at={at} />)}
      {/* one icon per camera: where you placed it, or where its calibration puts it */}
      {/* each camera as a model on its wall (or where its calibration puts it), with its name above */}
      {placeCameras(plan.cameras, data?.cameras ?? [], cameraName, [W, H]).map((c) => {
        const tone: CameraTone = toneOf?.(c.real) ?? 'live'
        const open = onCamera ? () => onCamera(c.real) : undefined
        const r = (c.heading * Math.PI) / 180
        const back = c.pinned ? WALL_THICKNESS / 2 : 0 // the plate sits on the wall's face, not inside it
        const pos = at(c.x + Math.cos(r) * back, c.y + Math.sin(r) * back, iconHeight)
        const title = `${c.label} · ${TONE_LABEL[tone].toLowerCase()}${open ? ' · click to open' : ''}`
        return (
          <group key={c.key}>
            <CameraModel position={pos} heading={c.heading} colour={TONE_COLOUR[tone]} scale={camScale} onClick={open} title={title} />
            {ready && (
              <Html position={at(c.x + Math.cos(r) * 0.3 * camScale, c.y + Math.sin(r) * 0.3 * camScale, iconHeight + 0.3 * camScale)} center zIndexRange={LABEL_Z}>
                <button type="button" onClick={open} disabled={!open} title={title}
                  style={{ all: 'unset', cursor: open ? 'pointer' : 'default', color: tokens.text, fontSize: 11, fontFamily: tokens.fontMono, whiteSpace: 'nowrap',
                    background: 'rgba(10,16,28,0.8)', border: `1px solid ${TONE_COLOUR[tone]}`, borderRadius: 4, padding: '1px 6px' }}>
                  {c.label}{open ? ' ↗' : ''}
                </button>
              </Html>
            )}
          </group>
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
            <circleGeometry args={[0.5, 24]} />
            <meshBasicMaterial color={tokens.accent} transparent opacity={0.35} depthWrite={false} />
          </mesh>
          <mesh position={at(p.x, p.y, 0.9)}>
            <capsuleGeometry args={[0.22, 1.25, 4, 12]} />
            <meshStandardMaterial color={tokens.accent} emissive={tokens.accent} emissiveIntensity={0.25} />
          </mesh>
          {ready && <Html position={at(p.x, p.y, 2.1)} center zIndexRange={LABEL_Z} style={{ pointerEvents: 'none' }}>
            <span style={{ color: tokens.text, fontSize: 11, fontFamily: tokens.fontMono, whiteSpace: 'nowrap',
              background: 'rgba(10,16,28,0.75)', padding: '1px 4px', borderRadius: 3 }}>{p.id.includes(':') ? '' : p.id}</span>
          </Html>}
        </group>
      ))}
      <OrbitControls makeDefault target={[0, 0, 0]} maxPolarAngle={Math.PI / 2.05} minDistance={Math.max(1.5, size * 0.08)} maxDistance={size * 3 + 20} />
    </Canvas>
  )
}

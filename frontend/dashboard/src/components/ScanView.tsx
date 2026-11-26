import { Line, OrbitControls } from '@react-three/drei'
import { Canvas } from '@react-three/fiber'
import { useMemo } from 'react'
import * as THREE from 'three'
import type { RoomScan } from '../api/types'
import { tokens } from '../theme/tokens'

/**
 * The 3D scan as a cloud of coloured points, seen from just behind the camera. Scan coordinates: x right, y up,
 * z away from the camera; three.js looks down −z, so z is flipped.
 */
export function ScanView({ scan }: { scan: RoomScan }) {
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry()
    const pos = new Float32Array(scan.points.length)
    for (let i = 0; i < scan.points.length; i += 3) {
      pos[i] = scan.points[i]
      pos[i + 1] = scan.points[i + 1]
      pos[i + 2] = -scan.points[i + 2]
    }
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(scan.colours.map((c) => c / 255)), 3))
    return g
  }, [scan])
  const mid = (scan.depth_min + scan.depth_max) / 2
  // the camera: a small pyramid at the origin pointing into the scene, the field of view it saw
  const t = Math.tan((scan.fov_deg * Math.PI) / 360) * 0.4
  const tip: [number, number, number] = [0, 0, 0]
  const corners: [number, number, number][] = [[-t, t * 0.75, -0.4], [t, t * 0.75, -0.4], [t, -t * 0.75, -0.4], [-t, -t * 0.75, -0.4]]
  return (
    <Canvas camera={{ fov: 55, near: 0.02, far: 100, position: [0.6, 0.5, 1.2] }} dpr={[1, 2]}
      style={{ background: tokens.bg, isolation: 'isolate' }} aria-label="3D scan of what the camera sees">
      <points geometry={geometry}>
        <pointsMaterial size={0.03} vertexColors sizeAttenuation />
      </points>
      {corners.map((c, i) => <Line key={i} points={[tip, c]} color={tokens.accent} lineWidth={1} />)}
      <Line points={[...corners, corners[0]]} color={tokens.accent} lineWidth={1} />
      <OrbitControls makeDefault target={[0, 0, -mid]} />
    </Canvas>
  )
}

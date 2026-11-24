// Layout of the simulated terminal used by the map (in map units, 1000 × 520). This is a fictional
// terminal, not a real airport. Zones and camera positions move to the backend's zone registry in Phase 2.
export type ZoneKind = 'landside' | 'security' | 'airside' | 'gates' | 'arrivals'

export interface Zone {
  id: string
  name: string
  kind: ZoneKind
  x: number
  y: number
  w: number
  h: number
}

export interface PlannedCamera {
  id: string
  zone: string
  x: number
  y: number
  /** direction the camera faces, in degrees (0 = right, 90 = down) */
  heading: number
}

export const ZONES: Zone[] = [
  { id: 'pier-a', name: 'Pier A · Gates A1–A20', kind: 'gates', x: 40, y: 70, w: 430, h: 70 },
  { id: 'pier-b', name: 'Pier B · Gates B1–B20', kind: 'gates', x: 530, y: 70, w: 430, h: 70 },
  { id: 'plaza', name: 'Airside Plaza & Retail', kind: 'airside', x: 300, y: 185, w: 400, h: 105 },
  { id: 'checkin', name: 'Check-in Hall', kind: 'landside', x: 40, y: 330, w: 300, h: 150 },
  { id: 'security', name: 'Security Screening', kind: 'security', x: 360, y: 330, w: 200, h: 150 },
  { id: 'reclaim', name: 'Baggage Reclaim', kind: 'arrivals', x: 580, y: 330, w: 210, h: 150 },
  { id: 'arrivals', name: 'Arrivals Hall', kind: 'arrivals', x: 810, y: 330, w: 150, h: 150 },
]

export const PLANNED_CAMERAS: PlannedCamera[] = [
  { id: 'CAM-01', zone: 'checkin', x: 110, y: 405, heading: 0 },
  { id: 'CAM-02', zone: 'checkin', x: 270, y: 405, heading: 180 },
  { id: 'CAM-03', zone: 'security', x: 400, y: 392, heading: 0 },
  { id: 'CAM-04', zone: 'security', x: 520, y: 450, heading: 270 },
  { id: 'CAM-05', zone: 'plaza', x: 500, y: 238, heading: 90 },
  { id: 'CAM-06', zone: 'pier-a', x: 255, y: 105, heading: 180 },
  { id: 'CAM-07', zone: 'pier-b', x: 745, y: 105, heading: 0 },
  { id: 'CAM-08', zone: 'reclaim', x: 685, y: 405, heading: 270 },
]

/** Map units per metre: the backend's floor is 200 m x 104 m, the map 1000 x 520 units. */
export const UNITS_PER_METRE = 5

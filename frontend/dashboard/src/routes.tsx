import type { RouteObject } from 'react-router-dom'
import { NAVIGATION } from './config/navigation'
import { AppShell } from './layout/AppShell'
import { CommandCentre } from './pages/CommandCentre'
import { ComputerVision } from './pages/ComputerVision'
import { LiveCameras } from './pages/LiveCameras'
import { PassengerFlow } from './pages/PassengerFlow'
import { PlannedPage } from './pages/PlannedPage'
import { ReidPage } from './pages/ReidPage'
import { SpatialPage } from './pages/SpatialPage'
import { SystemHealth } from './pages/SystemHealth'

const BUILT: Record<string, React.ReactNode> = {
  '/': <CommandCentre />,
  '/flow': <PassengerFlow />,
  '/cameras': <LiveCameras />,
  '/vision': <ComputerVision />,
  '/reid': <ReidPage />,
  '/spatial': <SpatialPage />,
  '/health': <SystemHealth />,
}

/** One route per navigation section; sections not built yet render their planned page. */
export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: NAVIGATION.map((s) => ({ path: s.path, element: BUILT[s.path] ?? <PlannedPage section={s} /> })),
  },
]

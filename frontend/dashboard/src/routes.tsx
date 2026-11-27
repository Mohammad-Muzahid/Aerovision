import { Navigate, type RouteObject } from 'react-router-dom'
import { NAVIGATION } from './config/navigation'
import { AppShell } from './layout/AppShell'
import { Analytics } from './pages/Analytics'
import { CommandCentre } from './pages/CommandCentre'
import { CopilotPage } from './pages/CopilotPage'
import { ComputerVision } from './pages/ComputerVision'
import { ModelPerformance } from './pages/ModelPerformance'
import { PassengerFlow } from './pages/PassengerFlow'
import { PlannedPage } from './pages/PlannedPage'
import { ReidPage } from './pages/ReidPage'
import { IncidentsPage } from './pages/IncidentsPage'
import { SecurityPage } from './pages/SecurityPage'
import { SettingsPage } from './pages/SettingsPage'
import { SpatialPage } from './pages/SpatialPage'
import { SystemHealth } from './pages/SystemHealth'

const BUILT: Record<string, React.ReactNode> = {
  '/': <CommandCentre />,
  '/flow': <PassengerFlow />,
  '/vision': <ComputerVision />,
  '/reid': <ReidPage />,
  '/spatial': <SpatialPage />,
  '/models': <ModelPerformance />,
  '/analytics': <Analytics />,
  '/assistant': <CopilotPage />,
  '/settings': <SettingsPage />,
  '/incidents': <IncidentsPage />,
  '/security': <SecurityPage />,
  '/health': <SystemHealth />,
}

/** One route per navigation section; sections not built yet render their planned page. */
export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      ...NAVIGATION.map((s) => ({ path: s.path, element: BUILT[s.path] ?? <PlannedPage section={s} /> })),
      { path: '/cameras', element: <Navigate to="/" replace /> }, // the camera wall moved to the Command Centre
    ],
  },
]

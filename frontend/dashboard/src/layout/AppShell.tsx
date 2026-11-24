import Box from '@mui/material/Box'
import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'
import { SignIn } from '../components/SignIn'
import { useAuth } from '../hooks/authContext'
import { AuthProvider } from '../hooks/useAuth'

export function AppShell() {
  return (
    <AuthProvider>
      <Gate />
    </AuthProvider>
  )
}

function Gate() {
  const { me, refresh } = useAuth()
  // the API decides; until it answers (or if it is down) the shell renders and shows its own status
  if (me && me.auth && !me.authenticated) return <SignIn setup={me.setup_required} onDone={refresh} />
  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <Sidebar />
      <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        <TopBar />
        <Box component="main" sx={{ flex: 1, p: 3, maxWidth: 1760, width: '100%', mx: 'auto' }}>
          <Outlet />
        </Box>
      </Box>
    </Box>
  )
}

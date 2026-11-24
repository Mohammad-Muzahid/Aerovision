import CssBaseline from '@mui/material/CssBaseline'
import { ThemeProvider } from '@mui/material/styles'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { routes } from '../routes'
import { SystemStatusProvider } from '../hooks/SystemStatus'
import { theme } from '../theme/theme'

/** Renders the whole app at `path` with the real providers. */
export function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  return render(
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <SystemStatusProvider>
        <RouterProvider router={router} />
      </SystemStatusProvider>
    </ThemeProvider>,
  )
}

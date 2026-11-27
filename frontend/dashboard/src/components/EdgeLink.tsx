import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { api } from '../api/client'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'
import { StatusPill } from './StatusPill'

const ROLE: Record<string, string> = {
  standalone: 'Standalone: cameras, analytics and history all run here',
  edge: 'Edge node: runs the cameras here and forwards events to the site',
  site: 'Site: accepts events from edge nodes',
  'edge+site': 'Edge node and site at once',
}

const ago = (iso: string | null) => {
  if (!iso) return 'never'
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  return s < 60 ? `${s} s ago` : s < 3600 ? `${Math.round(s / 60)} min ago` : new Date(iso).toLocaleString('en-GB')
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <Box sx={{ display: 'contents' }}>
      <Typography component="dt" variant="caption" color="text.secondary">{k}</Typography>
      <Typography component="dd" sx={{ m: 0, fontFamily: tokens.fontMono, fontSize: 12, overflowWrap: 'anywhere' }}>{v}</Typography>
    </Box>
  )
}

/** Edge-cloud link: this node's uplink to the site, and the nodes this site accepts. */
export function EdgeLink() {
  const edge = usePolling((s) => api.edge(s), 5000)
  const e = edge.data
  if (!e) return <Typography variant="caption" color="text.secondary">{edge.error ?? 'Loading…'}</Typography>
  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <Typography variant="body2">{ROLE[e.role]}</Typography>
      {e.uplink && (
        <Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
            <Typography variant="subtitle2">Uplink to site</Typography>
            <StatusPill state={e.uplink.connected ? 'healthy' : 'degraded'} />
            <Typography variant="caption" color="text.secondary">{e.uplink.connected ? 'Connected' : 'Site unreachable: events are kept and sent later'}</Typography>
          </Box>
          <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 3, rowGap: 0.75 }}>
            <Row k="Site" v={e.uplink.site_url} />
            <Row k="This node" v={e.uplink.node_id} />
            <Row k="Security" v={e.uplink.mtls ? 'Mutual TLS + node token' : 'Node token only'} />
            <Row k="Waiting to send" v={e.uplink.backlog.toLocaleString()} />
            <Row k="Sent" v={e.uplink.sent.toLocaleString()} />
            <Row k="Dropped (buffer full)" v={e.uplink.dropped.toLocaleString()} />
            <Row k="Last delivery" v={ago(e.uplink.last_success)} />
            {e.uplink.last_error && <Row k="Last error" v={e.uplink.last_error} />}
          </Box>
        </Box>
      )}
      {(e.role === 'site' || e.role === 'edge+site') && (
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>Edge nodes{e.site_mtls ? ' · mutual TLS required' : ' · token only'}</Typography>
          {e.nodes.length === 0 ? (
            <Typography variant="caption" color="text.secondary">No node has sent events yet.</Typography>
          ) : (
            <Box sx={{ display: 'grid', gap: 0.75 }}>
              {e.nodes.map((n) => (
                <Box key={n.node} sx={{ display: 'flex', gap: 1, alignItems: 'baseline', fontSize: 13 }}>
                  <Box sx={{ fontWeight: 600, flex: 1, minWidth: 0 }}>{n.node}</Box>
                  <Box sx={{ fontFamily: tokens.fontMono, fontSize: 12 }}>{n.events.toLocaleString()} events</Box>
                  {n.rejected > 0 && <Box sx={{ color: tokens.textMuted, fontSize: 12 }}>{n.rejected} rejected</Box>}
                  <Box sx={{ color: tokens.textFaint, fontSize: 12, width: 90, textAlign: 'right' }}>{ago(n.last_seen)}</Box>
                </Box>
              ))}
            </Box>
          )}
        </Box>
      )}
      {e.role === 'standalone' && (
        <Typography variant="caption" color="text.secondary">
          To split: on the edge machine set AEROVISION_EDGE_SITE_URL and AEROVISION_EDGE_TOKEN; on the site set
          AEROVISION_EDGE_TOKENS (node=token). See docs/architecture/edge-cloud-architecture.md.
        </Typography>
      )}
    </Box>
  )
}

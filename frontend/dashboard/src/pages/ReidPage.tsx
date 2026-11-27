import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import ArrowForwardOutlined from '@mui/icons-material/ArrowForwardOutlined'
import FingerprintOutlined from '@mui/icons-material/FingerprintOutlined'
import GroupsOutlined from '@mui/icons-material/GroupsOutlined'
import LinkOutlined from '@mui/icons-material/LinkOutlined'
import SwapHorizOutlined from '@mui/icons-material/SwapHorizOutlined'
import { api } from '../api/client'
import { EmptyState } from '../components/EmptyState'
import { KpiCard } from '../components/KpiCard'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { formatSeconds } from '../hooks/useZones'
import { tokens } from '../theme/tokens'

const STATE_TEXT = { off: 'Off', loading: 'Loading model…', running: 'Running', failed: 'Failed' } as const
const ago = (iso: string) => formatSeconds(Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000))

export function ReidPage() {
  const reid = usePolling((s) => api.reid(s), 2000)
  const { cameras } = useCameras(5000)
  const name = (id: string) => cameras.find((c) => c.id === id)?.name ?? id
  const r = reid.data
  const running = r?.state === 'running'

  return (
    <>
      <PageHeader title="Re-ID Intelligence"
        purpose="The same person across cameras, under one anonymous ID. No images or names are kept." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' }, mb: 2 }}>
        <KpiCard label="People in view now" icon={GroupsOutlined} value={running ? String(r.active_people) : null}
          hint="Counted once even when two cameras see them" />
        <KpiCard label="Identities" icon={FingerprintOutlined} value={running ? String(r.identities_in_window) : null}
          hint={r?.ttl_seconds ? `Seen in the last ${Math.round(r.ttl_seconds / 60)} min` : 'Seen recently'} />
        <KpiCard label="Seen on 2+ cameras" icon={LinkOutlined} value={running ? String(r.cross_camera) : null}
          hint={running ? `${r.linked_tracks} track links made` : 'Needs two live cameras'} />
        <KpiCard label="Handovers" icon={SwapHorizOutlined}
          value={running ? String(r.handovers.reduce((a, h) => a + h.count, 0)) : null}
          hint="Moves from one camera to another" />
      </Box>

      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(320px, 1fr)' } }}>
        <Panel title="Identities" subtitle="Most recent first · camera path in the order visited" flush>
          {running && r.identities.length > 0 ? (
            <Box sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>ID</TableCell><TableCell>Cameras</TableCell>
                    <TableCell align="right">Link similarity</TableCell><TableCell align="right">Last seen</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {r.identities.slice(0, 50).map((i) => (
                    <TableRow key={i.global_id}>
                      <TableCell sx={{ fontFamily: tokens.fontMono, fontWeight: 600 }}>{i.global_id}</TableCell>
                      <TableCell>
                        <Box sx={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 0.5 }}>
                          {i.cameras.map((c, k) => (
                            <Box key={`${c}-${k}`} sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
                              {k > 0 && <ArrowForwardOutlined sx={{ fontSize: 14, color: tokens.textFaint }} />}
                              <Chip size="small" label={name(c)}
                                variant={i.current_cameras.includes(c) ? 'filled' : 'outlined'} />
                            </Box>
                          ))}
                        </Box>
                      </TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>
                        {i.match_similarity != null ? i.match_similarity.toFixed(2) : '—'}
                      </TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>
                        {i.current_cameras.length ? 'in view' : `${ago(i.last_seen)} ago`}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          ) : (
            <EmptyState icon={FingerprintOutlined}
              title={running ? 'No one identified yet' : r?.state === 'failed' ? 'Re-ID failed to start' : 'Re-ID not running'}
              detail={r?.error ?? (running
                ? 'A person gets an ID after about 1.5 s in clear view (three good crops).'
                : r && !r.enabled ? 'Re-ID is switched off (AEROVISION_REID_ENABLED).' : 'Waiting for the model…')} />
          )}
        </Panel>

        <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
          <Panel title="Camera to camera" subtitle="Handovers and mean time between cameras">
            {running && r.handovers.length > 0 ? (
              <Box sx={{ display: 'grid', gap: 1 }}>
                {r.handovers.map((h) => (
                  <Box key={`${h.from_camera}-${h.to_camera}`} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <Typography variant="body2" noWrap sx={{ flex: 1, minWidth: 0 }}>
                      {name(h.from_camera)} → {name(h.to_camera)}
                    </Typography>
                    <Typography variant="body2" sx={{ fontFamily: tokens.fontMono, fontWeight: 600 }}>{h.count}</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ width: 64, textAlign: 'right' }}>
                      {formatSeconds(h.mean_transit_seconds)}
                    </Typography>
                  </Box>
                ))}
              </Box>
            ) : (
              <Typography variant="caption" color="text.secondary">
                Appears when a person seen by one camera is recognised on another.
              </Typography>
            )}
          </Panel>
          <Panel title="Walking times" subtitle="Least time between calibrated cameras' floor areas · faster reappearances are not linked">
            {r && r.transitions.length > 0 ? (
              <Box sx={{ display: 'grid', gap: 1 }}>
                {r.transitions.map((t) => (
                  <Box key={`${t.from_camera}-${t.to_camera}`} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <Typography variant="body2" noWrap sx={{ flex: 1, minWidth: 0 }}>
                      {name(t.from_camera)} ↔ {name(t.to_camera)}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">{t.distance_m === 0 ? 'overlap' : `${t.distance_m.toFixed(1)} m`}</Typography>
                    <Typography variant="body2" sx={{ fontFamily: tokens.fontMono, width: 64, textAlign: 'right' }}>
                      {t.min_seconds === 0 ? '0 s' : formatSeconds(t.min_seconds)}
                    </Typography>
                  </Box>
                ))}
              </Box>
            ) : (
              <Typography variant="caption" color="text.secondary">
                Appears when two or more cameras are calibrated on 3D Spatial View. Until then any camera can follow any other.
              </Typography>
            )}
          </Panel>
          <Panel title="Model">
            <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 3, rowGap: 1 }}>
              {([
                ['State', r ? STATE_TEXT[r.state] : '—'],
                ['Model', r?.model ?? '—'],
                ['Device', r?.device?.toUpperCase() ?? '—'],
                ['Link threshold', r?.threshold != null ? `similarity ≥ ${r.threshold}` : '—'],
                ['Candidates', r?.threshold_low != null ? `${r.threshold_low} to ${r.threshold}: wait for more images` : '—'],
                ['Waiting now', r ? String(r.pending_tracks) : '—'],
                ['Ruled out by walking time', r ? String(r.refused_unreachable) : '—'],
                ['Crops embedded', r ? r.crops_embedded.toLocaleString() : '—'],
                ['Crops dropped', r ? r.crops_dropped.toLocaleString() : '—'],
                ['Time per batch', r?.embed_ms != null ? `${r.embed_ms} ms` : '—'],
              ] as const).map(([k, v]) => (
                <Box key={k} sx={{ display: 'contents' }}>
                  <Typography component="dt" variant="caption" color="text.secondary">{k}</Typography>
                  <Typography component="dd" sx={{ m: 0, fontFamily: tokens.fontMono, fontSize: 12 }}>{v}</Typography>
                </Box>
              ))}
            </Box>
          </Panel>
        </Box>
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>
        Privacy: each person is reduced to 512 numbers describing appearance (clothing colours and shapes), held in
        memory only and forgotten {r?.ttl_seconds ? Math.round(r.ttl_seconds / 60) : 30} minutes after they were last seen.
        No face recognition, no images stored. Matching can be wrong when people dress alike; links show their similarity.
      </Typography>
    </>
  )
}

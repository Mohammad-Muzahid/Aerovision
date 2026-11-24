# Privacy

This prototype uses synthetic and public data only. The design below is what a real deployment would require.

| Principle | How |
|---|---|
| Data minimisation | Store aggregates and anonymised tracks, not video or images; Re-ID embeddings live in memory only |
| Anonymisation | Random IDs that expire with the track; no names, faces, boarding-pass or document data |
| No face recognition | The platform does not identify people; Re-ID uses whole-body appearance for flow analytics only |
| Retention | Defaults in [data-flow](../architecture/data-flow.md); enforced by scheduled deletion jobs |
| Access control | Role-based (see security architecture); Re-ID journeys need ANALYST or above |
| Encryption | TLS in transit; encrypted volumes and database at rest |
| Auditability | Every access to journeys, evidence and exports is audit-logged |
| Evidence images | Faces blurred before storage; kept only for incidents; short retention |
| Legal basis | A real deployment needs a data-protection impact assessment and local legal review before go-live |

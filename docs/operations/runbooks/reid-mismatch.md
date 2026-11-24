# Runbook: Re-ID links the wrong people, or misses links

**Symptom:** the Re-ID page shows one ID for two different people, or the same person gets new IDs on each
camera.

## Why it happens
Re-ID compares appearance (clothing colours and shapes) only. People dressed alike (uniforms, dark suits) look
the same; lighting differences between cameras make one person look different. Crops are only taken when the
person is at least 64 px tall, confident, and not cut off by the image edge.

## Tune
- Wrong links: raise `AEROVISION_REID_THRESHOLD` (default 0.6), for example to 0.7.
- Missed links: lower it, for example to 0.55, and make sure people are seen whole and large enough.
- Check the "Link similarity" column: links just above the threshold are the uncertain ones.

## Privacy
Identities are anonymous counters, kept in memory only, and forgotten 30 minutes after last seen. No images.

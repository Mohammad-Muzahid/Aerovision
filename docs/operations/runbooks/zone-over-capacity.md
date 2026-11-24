# Runbook: zone over capacity

**Alert:** "<zone> is over capacity" (critical). Raised when more people than the zone's capacity have been
inside for 5 s. Clears when the count has been at or below capacity for 5 s.

## Check first
1. **Flight & Passenger Flow**: the zone card shows people now, capacity, average and longest stay.
2. **Computer Vision**: look at the live image. Are the counted people really inside the zone? A person counts
   when their feet are inside the drawn area.
3. Is the count inflated? Bags, reflections or posters detected as people, or one person counted twice
   after the tracker lost them (ID switch), raise the count. Compare with the image.

## Respond (operations)
- Queue zones: open another desk or lane; announce the alternative.
- Gate zones: start boarding by groups, open the second door, move waiting passengers to seating.
- Security: inform the security supervisor; do not redirect people through unscreened areas.
- Re-check in 5 minutes; the alert clears by itself when the zone is back under capacity.

## If the alert is false
- Redraw the zone tighter around the floor area that matters (Computer Vision → Draw zone).
- Raise the capacity if the configured value is wrong.
- Record it: false alerts are a model-quality issue (see the model performance runbook).

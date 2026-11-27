# Responsible AI

## Use limits

- Outputs support human operators. **No model output triggers a security action automatically**, however high its
  confidence score. A confidence score measures model certainty, not correctness.
- The assistant states only what tools returned, separates *observed* from *interpreted*, and says when it does not know.
- VLM findings are created as *needs review*.

## Known limitations and risks

| Risk | Example | Mitigation |
|---|---|---|
| False positives | A bag next to its owner flagged as unattended | Human review; dwell-time rules; confidence shown |
| False negatives | Occluded person missed in a dense queue | Density estimated per zone, not only from counts |
| Bias | Detection or Re-ID accuracy varying with clothing, skin tone, mobility aids, lighting | Evaluate per subgroup on public data where labels allow; report gaps; include wheelchairs and mobility aids in test sets |
| Distribution shift | New camera angle or lighting | Monitor confidence and accuracy over time; alert on drift (REID_ACCURACY_DEGRADATION) |
| Over-trust | Operators accepting AI interpretation as fact | UI labels AI content; evidence always one click away |

## Accountability

Every model has a record in `models/README.md` (source, licence, training data, evaluation results, limitations).
Changes to models or thresholds are versioned and audit-logged.

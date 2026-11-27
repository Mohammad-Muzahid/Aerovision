# ai — assistant, VLM and retrieval (Phase 7)

| Folder | Contents |
|---|---|
| `agents/` | The operations copilot: plans, calls tools, answers with sources |
| `tools/` | Typed tools over platform data (`get_camera_status`, `get_passenger_density`, …). The assistant can only state what a tool returned |
| `vlm/` | Vision-language scene understanding on selected frames; outputs carry confidence and require human review |
| `rag/` | Retrieval over runbooks and documentation for incident guidance |
| `prompts/` | Versioned prompt templates |

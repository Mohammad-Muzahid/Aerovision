# AI architecture

> Status: Phase 7 (v0.8.0) implements the assistant (`ai/agents/copilot.py`, read-only tools in
> `ai/tools/platform.py`), RAG over `docs/` (`ai/rag/index.py`) and VLM scene review (`ai/vlm/describe.py`),
> all on local models through Ollama (qwen3:14b, nomic-embed-text, qwen2.5vl:3b). No cloud model is used;
> a Claude provider would need the owner's approval because it costs money.

## Principles

1. **Grounded, not generated.** The assistant answers only from tool results. If no tool can answer, it says so.
2. **Observed vs interpreted.** Every answer has two clearly separated parts: *Observed* (tool data with
   timestamps and sources) and *Interpretation* (the model's reasoning, marked as such).
3. **Human in the loop.** Neither the assistant nor the VLM makes security decisions. They summarise and
   suggest; an operator decides.

## Components

```text
question ─► agent (ai/agents) ─► tool calls (ai/tools) ─► API / PostgreSQL / Redis
                │                                         │
                └──► RAG (ai/rag): runbooks, docs ◄───────┘
                │
                └──► answer = { observed: [...facts with sources], interpretation: "...", confidence }
```

| Tool | Returns |
|---|---|
| `get_camera_status()` | Per camera: state, FPS, latency, last frame time |
| `get_passenger_density(zone?)` | People per m² per zone, with window and timestamp |
| `get_queue_status(zone?)` | Queue length and estimated wait |
| `get_tracking_history(global_id)` | Anonymised camera transitions with times |
| `get_incidents(status?)` | Incidents with evidence |
| `get_system_health()` | Component states (same source as `/ready`) |
| `get_model_metrics()` | Measured latency, FPS, accuracy per model and backend |
| `get_zone_analytics(zone, window)` | Trends for a zone |

Tools return Pydantic models; the agent receives JSON and must cite which tool each fact came from.

## VLM scene understanding

Runs on selected frames or short clips (triggered by an analytics event or an operator), not on every frame.
Output: scene labels (crowding, queue formation, possible unattended object, congestion, anomaly) each with a
confidence, plus a short description. Every VLM finding is created as *needs review* and is never escalated
automatically. Candidate models: open-weight VLMs that run locally on the Mac for development; the model
choice and its measured accuracy will be documented in Phase 7.

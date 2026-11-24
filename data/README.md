# data

Datasets never go into git (see `.gitignore`); scripts in `scripts/data/` recreate them.

| Folder | Contents |
|---|---|
| `raw/` | Downloads as published (public datasets, prerecorded clips) |
| `processed/` | Derived data: frames, crops, annotations in the project's format |
| `synthetic/` | Generated scenes and camera streams for the demo |

Rules: only public or self-generated data; no real passenger data; record each dataset's source and licence here.

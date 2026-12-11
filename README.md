# arena-vision

Free-zone detection on the Eurobot 2027 arena from a single phone camera.
Course project (4EISA Image Processing). Tested on a 9.5 % scale model printed on A4;
all dimensions are expressed in millimetres of the real table (3000 × 2000 mm),
whatever the size of the arena actually filmed.

Pipeline: registration with the 4 floor ArUco markers (IDs 20–23, recomputed every frame)
→ top view → colour space → difference with a reference photo of the empty arena
→ threshold → morphology → contours → occupancy grid.

## Run

```bash
uv run arena-app
```

1. Pick a camera (e.g. the `scrcam` virtual camera) or open an image / video file.
2. With the arena empty, click **Take reference photo**.
3. Add obstacles: the grid shows free (green) and occupied (red) cells.

`Save snapshot` writes the raw frame and the displayed view to `captures/`.
The `view` list shows the intermediate images of the pipeline.

## Layout and authorship

| Path | Content | Author |
|---|---|---|
| `src/arena_vision/detector.py` | image processing (`Detector`) | Josué Dubois |
| `src/arena_vision/api.py` | data types shared with the app (`Param`, `Result`) | Claude |
| `src/arena_app/` | PySide6 application: sources, overlay, settings | Claude |

Library API:

```python
detector = arena_vision.Detector()
detector.params                    # list of Param, the app builds one editor per Param
detector.set_param(name, value)
detector.set_reference(frame)
result = detector.process(frame)   # markers, grid, cell_mm, to_image(points_mm), debug
```

## Journal

- 2026-12-10 — API agreed; application written by Claude against a placeholder detector.
- 2026-12-10 — Model scale corrected to 9.5 %; single unit = real-table mm; grid resolution
  picked from a list (12x8 … 120x80, default 60x40).
- 2026-12-11 — App settings and reference photo persist across restarts (`~/.config/arena-vision/`).
- 2026-12-11 — Test campaign (snapshots in `captures/`, notes in `captures/notes.txt`);
  rough French draft of the report body in `report.typ`.
- 2026-12-11 — Report rewritten into English and cut
  towards the 5-page limit.

## AI usage log

Model: Claude Opus 5.5 (`claude-opus-5-5`) through Claude Code (desktop app).

- 2026-12-10 — Discussion of the pitch (UI toolkit, reference image, settings, API).
  Claude wrote `src/arena_app/`, `src/arena_vision/api.py` and the placeholder
  `detector.py`, plus this README. Context given: the lab PDFs, `assignment.pdf`,
  `table.pdf`, a photo of the model and the `scrcam` help text.
- 2026-12-11 — Claude added settings and reference-photo persistence to `src/arena_app/window.py`
  (prompt: keep the parameters, and the reference image, once modified).
- 2026-12-10/11 — In the Claude app (agent mode, linked to the project folder), Claude proposed
  the report structure from `assignment.pdf`, created the Typst skeleton and title page
  (`report.typ`, ECAM logo in `figures/`), then rewrote the French draft into English and cut
  the body towards 5 pages (section 2 in prose, merged figures, smaller photo). Context given:
  `assignment.pdf`, the code, the snapshots and `captures/notes.txt`
  (prompts: propose a structure; translate and reformulate the draft).

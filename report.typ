#let title = "Free-zone detection on the Eurobot 2027 arena"
#let subtitle = "Locating obstacles from a single phone camera"
#let author = "Josué Dubois"
#let repo = "https://github.com/josue-dubois/image-processing-lab"
#let video = "https://youtu.be/JxbwB_FzMJs"

#set document(title: title, author: author)
#set text(lang: "en", size: 11pt)
#set par(justify: true)
#set page(paper: "a4", margin: 2.5cm)

#let shot(stamp, label) = stack(
  spacing: 3pt,
  image("captures/" + stamp + "-view.png", width: 100%),
  align(center, text(8pt)[#label]),
)
#let shots(n, ..items) = grid(columns: (1fr,) * n, gutter: 4pt, ..items)

// ---------- Title page ----------
#page(margin: (x: 2.5cm, y: 3cm))[
  #align(center)[
    #image("figures/ecam-logo.png", width: 45%)
    #v(1fr)
    #text(14pt)[[4EISA] Image Processing — Assignment]
    #v(1em)
    #text(24pt, weight: "bold")[#title]
    #v(0.5em)
    #text(15pt, style: "italic")[#subtitle]
    #v(1fr)
    #text(13pt)[#author]
    #v(0.5em)
    December 2026
    #v(2em)
    #table(
      columns: 2, stroke: none, align: (right, left),
      [*Code*], link(repo),
      [*Demo*], link(video),
    )
  ]
]

// ---------- Body (5 pages max) ----------
#set heading(numbering: "1.1")
#set page(numbering: "1")
#counter(page).update(1)

= Context and expected results

Eurobot 2027, themed "The Legend of Camelot", is played by autonomous robots on a
3000 × 2000 mm table, with game elements (stones) that move during the match. To plan a path, a
robot must know which parts of the table are free.

This project uses an external camera to turn a single image into an occupancy grid of the table.
The grid is expressed in real millimetres, its resolution is adjustable (from 12 × 8 to 120 × 80,
i.e. cells of 250 to 25 mm), and it is overlaid live on the camera image (green: free, red:
occupied).

The test bench (@fig-model) is a 9.5 % scale model printed on A4. Brown blocks stand for stones
and grey blocks for robots, their grey deliberately close to that of the paved paths as a
robustness test. All dimensions, in the code and in this report, are real-table millimetres;
model dimensions are obtained by multiplying by 0.095 (a 50 mm cell is 4.75 mm on the model, and
areas scale by 0.095²).

The camera is an Android phone on a makeshift stand that is not very rigid, so the viewpoint
keeps moving slightly. Its stream reaches the computer as a V4L2 webcam through `scrcam`, an
in-house tool based on scrcpy. This was not a deliberate choice but the hardware at hand. It is
nonetheless a useful one: with a moving viewpoint, phone optics and in-phone image processing,
conditions are far from ideal, so a result that is usable here can only improve with a proper
setup (fixed, calibrated camera).

One concession must be stated. The camera stands about 40 cm above the model, i.e. ≈ 4.2 m at
real scale (40 / 0.095), whereas at Eurobot it would be around 1.6 m (≈ 15 cm on the
model)#footnote[Eurobot 2027 general rules, provided on Moodle for the course [4EOPE40] Robotics
project, ECAM: #link("https://moodle.ecam.be/course/view.php?id=89") (students only).]. This is
a physical limit of the stand, and it favours the method: the view is more vertical than in
reality, so there is less parallax.

The expected result is a reliable, real-time grid, including for grey robots on grey ground.

#figure(
  image("figures/model.jpg", width: 50%),
  caption: [9.5 % scale model of the Eurobot 2027 table on A4: stones (brown blocks), robots
    (grey blocks) and four floor ArUco markers (IDs 20–23). Set-up photo, not an application
    capture.],
) <fig-model>

= Key challenges

*Geometry.* The stand moves at the slightest touch, so the image must be registered to the table
at every frame: no fixed homography can be used. Only four floor markers are available, inside
the table (centres 600 mm from the edges, not in the corners), so the homography is extrapolated
towards the edges. A hand or an object can hide them, and the blocks carry ArUco markers of their
own that must be ignored. The top view also assumes that everything lies on the floor plane
(z = 0): a tall object spills beyond its real footprint, on the side away from the camera, and
hides what lies behind it. This parallax is accepted as a limitation, not handled. Finally,
nothing is known about the part of the table outside the image.

*Appearance.* The printed arena is busy and multicoloured (grey pavers, black and white rails,
logo, coloured areas), which rules out defining objects by their colour; hence the comparison
with a *reference photo of the empty arena*. Some colours are close: grey robots on grey pavers,
brown stones on brown wooden bridges. Cast shadows, and the phone's automatic exposure and white
balance, change the colours between the reference and the current frame.

*Resolution and speed.* The 600 × 400 px top view (0.2 px/mm) leaves 5 px for a 25 mm cell, the
lower limit and the resolution finally retained, and processing must keep up with the 30 fps
camera stream.

= Strategy and implementation

Each step of the pipeline (@fig-pipeline) relies on a notion from the course, and every
parameter can be tuned live in the application.

#figure(
  {
    let step(name, detail) = box(stroke: 0.6pt, inset: 5pt, radius: 3pt, width: 100%)[
      #align(center)[#strong(name) \ #text(7.5pt, detail)]
    ]
    set text(9pt)
    grid(
      columns: (1fr, auto) * 4 + (1fr,),
      align: center + horizon,
      column-gutter: 3pt,
      row-gutter: 6pt,
      step[Frame][camera, every frame], [→],
      step[ArUco][IDs 20–23 only], [→],
      step[Homography][table mm → image px], [→],
      step[Top view][600 × 400 px], [→],
      step[Colour + blur][Lab, Gaussian],
      [], [], [], [], [], [], [], [], [↓],
      step[Grid][occupied fraction per cell], [←],
      step[Contours][minimum area in mm²], [←],
      step[Morphology][opening + closing], [←],
      step[Threshold][global], [←],
      step[Difference][with the reference photo (top view)],
    )
  },
  caption: [Processing pipeline, run on every frame. The reference photo of the empty arena is
    taken once, from the application, and goes through the same steps up to "colour + blur".],
) <fig-pipeline>

+ *Registration*: ArUco markers (`DICT_4X4_50`) are detected and only IDs 20–23 are kept, so the
  markers on the blocks are ignored. The table-to-image homography is fitted by least squares
  (`findHomography`) on *all corners* of the visible markers, and recomputed at every frame. At
  least two markers are required: their 8 corners are twice the 4 points a homography needs, and
  they span a large enough part of the table for a stable fit.
+ *Top view*: `warpPerspective` produces a 600 × 400 px image (0.2 px/mm). The key idea is that
  the reference photo is also stored as a top view: it no longer depends on the viewpoint it was
  taken from, and can be compared with any later frame, even after the phone has moved.
+ *Colour space and blur*: a Gaussian blur reduces sensor noise and small misalignments, then the
  image is converted to the selected space: grey, BGR, HSV (with a circular hue difference), Lab,
  or Lab without L (`lab_ab`), which discards lightness and should therefore ignore shadows.
+ *Difference*: per-pixel Euclidean distance between frame and reference, over all channels of
  the selected space.
+ *Threshold*: a fixed global threshold gives a binary mask.
+ *Morphology*: an opening removes isolated noise, then a closing fills holes inside objects,
  with an elliptic kernel. Kernel and blur sizes are forced odd (`k | 1`): 0 becomes 1 (no
  effect), 6 becomes 7 and 10 becomes 11.
+ *Contours*: external contours smaller than `min_area_mm2` are discarded, the others are filled.
  Expressed in mm², this limit does not depend on the top-view resolution.
+ *Grid*: the mask is resized to the grid size with `INTER_AREA`, which gives the occupied
  fraction of each cell; a cell is occupied when this fraction exceeds `occupied_pct`.

The settings retained, chosen during the tests of @sec-results (last value giving a good result),
are: Lab, threshold 18, blur 15, kernel 6 (→ 7), 1 iteration, minimum area 1000 mm², occupied
30 % and a 120 × 80 grid (25 mm cells, the finest offered).

The image processing library (`arena_vision`, written by me) is kept separate from the PySide6
application (`arena_app`: source selection, overlay, settings, debug views, snapshots,
persistence of the settings and of the reference), which was generated with AI (see
@appendix-ai). The detector declares its parameters and the interface is built from them.

Camera settings (`scrcam`): a 1920 × 1080 session at 30 fps, with the phone filming upright; the
image is cropped to its useful half (the table) and rotated by 270°, giving 960 × 1080 px frames.
The main lens is used with focus fixed at 35 cm (camera ≈ 40 cm above the model), software
sharpening off, optical stabilisation on and electronic stabilisation off, since EIS warps the
image. Exposure and white balance are locked (`ae-lock`, `awb-lock`) while framing the empty
arena, just before the reference photo is taken, so that colours remain comparable between the
reference and later frames.

= Results and discussion <sec-results>

All results are qualitative, taken from application snapshots ("Save snapshot"). In the
"camera + overlay" view, markers are drawn in cyan with their ID, the arena border in yellow and
the grid in green and red.

== Registration and marker occlusion

#figure(
  shots(4,
    shot("20261211-010722", [(a) 4 markers]),
    shot("20261211-010922", [(b) 1 hidden]),
    shot("20261211-011257", [(c) 2 hidden]),
    shot("20261211-011416", [(d) 3 hidden]),
  ),
  caption: [Robustness of the registration when a hand hides floor markers.],
) <fig-occlusion>

With the empty arena (@fig-occlusion a), all markers are detected, the yellow border is well
placed and every cell is green. With one marker hidden (b), the border moves slightly around its
true position, a negligible effect. With two hidden (c), the homography can still be computed,
but only from two markers on the same side; the extrapolation then misplaces the border. With
three hidden (d), fewer than two markers remain: there is no homography, hence no border and no
grid. The hand itself is correctly marked as occupied in (b) and (c), since it is not in the
reference.

== Top view and colour spaces

#figure(
  shots(3,
    shot("20261211-012245", [(a) top view]),
    shot("20261211-012256", [(b) Lab]),
    shot("20261211-012337", [(c) grey]),
    shot("20261211-012500", [(d) BGR]),
    shot("20261211-012522", [(e) HSV]),
    shot("20261211-012753", [(f) Lab without L]),
  ),
  caption: [Top view of the test scene (a) and difference view for each colour space (b–f),
    with the same other settings (captured before the fine tuning of the following parameters).],
) <fig-colour>

@fig-colour a shows the top view of the test scene, in which stones and robots were placed
"gently", never on a floor area of similar colour (that case is discussed in @sec-limits).
Parallax is already visible: the sides of tall objects can be seen, whereas a perfect top view
would only show their tops.

Lab (b) and grey (c) are almost identical: objects are sharp and there is little noise. BGR (d)
gives a stronger difference but also picks up noise. HSV (e) is nearly as strong as BGR but
noisier, catching in particular the printed pebbles of the quarries at the top and bottom. The
likely reason is that hue is unreliable on weakly saturated colours such as grey, and jumps at
the slightest change. Lab without L (f) shows almost no difference: the grey objects and
the grey floor are neutral (a and b at the centre of their range), so everything lies in the
lightness that was removed. Although it is in theory the most robust to shadows, this space is
useless for grey robots. Lab gives the best result, ahead of BGR and its noise, and is kept for
the following tests.

== Parameter tuning

#figure(
  box(width: 80%, shots(3,
    shot("20261211-013330", [(a) threshold 5]),
    shot("20261211-013541", [(b) threshold 18]),
    shot("20261211-013430", [(c) threshold 50]),
    shot("20261211-013705", [(d) blur 0 (→ 1)]),
    shot("20261211-013838", [(e) blur 31]),
    shot("20261211-013925", [(f) blur 15]),
    shot("20261211-014111", [(g) kernel 0 (→ 1)]),
    shot("20261211-014144", [(h) kernel 10 (→ 11)]),
    shot("20261211-014304", [(i) kernel 6 (→ 7)]),
  )),
  caption: [Tuning of the threshold (a–c: threshold view, Lab), the blur (d–f: threshold view,
    threshold 18) and the morphology kernel (g–i: morphology view, 1 iteration).],
) <fig-tuning>

*Threshold* (@fig-tuning a–c): at 5 a lot of noise is kept, and at 50 too few pixels pass,
leaving holes in the objects. At 18, just at the limit where noise disappears, the value is
ideal for these conditions.

*Blur* (@fig-tuning d–f): without blur, noise comes back and objects appear as outlines rather
than solid blobs; at 31 the noise is gone but shapes are rounded. A blur of 15 is the compromise.

*Morphology* (@fig-tuning g–i): a kernel of 10 makes shapes too geometric and cuts objects in
places. A kernel of 6 is the compromise, and removes curved black traces that appeared on the
robot.

#figure(
  shots(3,
    shot("20261211-014921", [(a) contours, 2000 mm²]),
    shot("20261211-015321", [(b) morphology]),
    shot("20261211-015437", [(c) contours, 1000 mm²]),
  ),
  caption: [Minimum contour area, with a small fluorescent green object added.],
) <fig-area>

*Minimum area* (@fig-area): a small fluorescent green piece is added, covering ≈ 12 mm² of the
model seen from above, i.e. 12 / 0.095² ≈ 1330 mm² of real table. With a minimum of 2000 mm² it
is not outlined (a), although the morphology mask shows that it is detected (b); with 1000 mm² it
is outlined (c), consistently with 1000 < 1330 < 2000. This setting trades the smallest
detectable obstacle against noise.

#figure(
  shots(2,
    shot("20261211-015633", [(a) occupied 90 %, 60 × 40]),
    shot("20261211-020048", [(b) occupied 30 %, 120 × 80]),
  ),
  caption: [Final grid (camera + overlay view).],
) <fig-grid>

*Grid* (@fig-grid): with `occupied_pct` at 90 % instead of 30 % (a), red areas shrink and the
cells partly covered at object edges become free, which is dangerous for a robot; 30 % is the
right value in these conditions. This comparison is made with (b), at another resolution, as no
other capture was available once the test bench had been dismantled. Going from 60 × 40 to
120 × 80 (b) gives a finer grid without more false positives, but the frame rate drops from 20
to 13 fps (application counter) on an Asus Zenbook Pro Duo laptop (12th-generation Intel Core i5,
integrated GPU, OpenCV running on the CPU only).

== Limitations <sec-limits>

#figure(
  shots(4,
    shot("20261211-020638", [(a) single stone]),
    shot("20261211-020923", [(b) bridge, rampart]),
    shot("20261211-021445", [(c) robot]),
    shot("20261211-021621", [(d) pen behind]),
  ),
  caption: [Difficult cases: similar colours and relief.],
) <fig-limits>

*Stacked objects* (@fig-limits a): when three stones were stacked in the upper middle quarry
(@fig-grid b), a good half of the stack was not marked; with a single stone, it is clearly
marked. The top of the stack is seen far from its footprint (parallax), and its sides have the
same colour as the quarry.

*Similar colours* (@fig-limits b): compared with (a), a brown stone was placed on a brown wooden
bridge and a grey robot on a grey paved rampart; both are only partly detected. This is the
planned robustness test, and it shows the limit of a colour-difference method.

*Relief* (@fig-limits c, d): the robot area is correctly detected (c). In (d), a pen lies on the
floor just behind the robot, and much of it falls inside the robot's red area, although it should
be seen on the floor. The area behind a tall object is projected as occupied by that object,
whereas it is actually *unknown*.

*Out-of-view areas*: parts of the table outside the image are marked as occupied, since they are
black in the top view and therefore differ from the reference. This is cautious for a robot, but
wrong (observed during the tests, no capture).

== Discussion

Most captures were taken in good conditions (stable lighting, locked exposure and white balance,
a "gentle" scene); the others (similar colours, stacks, relief) serve as comparison. The stand is
not rigid, but the camera stayed mostly still during the captures and, above all, it was placed
higher than Eurobot will allow (≈ 4.2 m at real scale instead of 1.6 m), which reduces parallax.
With a camera at 1.6 m, the spill of tall objects and the hidden areas would be much larger.

The registration is robust (one hidden marker has almost no effect), objects whose colour differs
from the floor are well detected, live tuning is simple and the system runs in real time (13 fps
at 120 × 80, 20 fps at 60 × 40). Similar colours, stacked objects and relief remain its limits.

= Further work

- *An "unknown" state* in the grid (three states instead of two), for out-of-view areas and for
  areas hidden behind objects, instead of marking them as occupied.
- *Relief*: use the ArUco markers on the objects, together with the known height of their plane
  (z axis), to recover the true footprint (`solvePnP`, known heights of stones and robots); detect
  object edges; add a second camera.
- *Redundancy* with other localisation methods (object markers, edges…) to
  correct the similar-colour cases.
- *Registration*: camera calibration (lens distortion).
- *Stability*: temporal smoothing or hysteresis of the grid, an adaptive reference to follow
  lighting drift, an automatic threshold (Otsu).
- *Real conditions*: tests on a full-size table with a fixed camera at the right height.

With a better setup and redundancy with other localisation methods, such a system could prove
useful and effective at Eurobot.

// ---------- Appendices (not counted in the page limit) ----------
#pagebreak()
#counter(heading).update(0)
#set heading(numbering: "A.1")

= Use of generative AI <appendix-ai>

== Disclosure

- *Model*: Claude Opus 5.5 (`claude-opus-5-5`, Anthropic), used in the Claude app in agent mode,
  with access to the project folder (reading files, running commands, writing files).
- *Produced by the AI*: the PySide6 application (`src/arena_app/`) and the shared data types
  (`src/arena_vision/api.py`); the README; the suggested camera settings for `scrcam`; the
  English rewriting of this report.
- *Not produced by the AI*: `src/arena_vision/detector.py`, i.e. all the image processing related
  to the course (ArUco, homography, colour spaces, threshold, morphology, contours). The tests,
  captures, observations and parameter choices are mine.
- *Traceability*: each file states its author in its docstring, and the README keeps a dated AI
  usage log (date, request, output, context given).

== Prompt engineering

- *No copy-pasting into a chat*: the AI works directly in the project folder, reads the code and
  documents, and writes the files. My role is to set the direction, decide and check.
- *A division of work set from the start and restated at each session*: the AI handles the
  "plumbing" (interface, display, settings, persistence), I handle everything related to
  computer vision. The rule is explicit: the AI never writes the detector.
- *Discussing before coding*: the first session produced a specification without a single line of
  code (UI library, reference photo taken from the application rather than `table.pdf`, list of
  settings, API). The AI proposes and asks questions; I decide.
- *The API as a contract*: we froze the interface between library and application (`Detector`,
  `Param`, `Result`). The AI wrote the application against an empty detector, then I implemented
  the detector without touching the application, so neither side could break the other.
- *Context given*: the lab and project statements (`assignment.pdf`), the table plan
  (`table.pdf`), a photo of the model and the `scrcam` help text; later, my test notes and
  captures. Decisions are recorded as they are taken, so that the AI finds them from one session
  to the next.
- *Short natural-language prompts in French, then iteration*. A real example: "garde les
  paramètres, et l'image de référence, une fois modifiés" ("keep the settings, and the reference
  image, once changed"), which led to the persistence of the settings in the application.
- *The report in several phases*: my tests, notes and captures → draft → review, with points to
  check left as comments (AI) → my answers → English rewriting (AI). The content comes from me;
  the AI structures and rewrites it.

== Criticism

*Learning and dependence.* A tool that produces quickly and well makes it tempting to hand over
what one is supposed to learn. The risk is to submit a working project without understanding its
core, and without being able to redo it alone. Lee et al. [1] surveyed 319 knowledge
workers about 936 real examples of use: the more they trusted the AI for a task, the less
critical thinking they reported, and the more confident they were in themselves, the more they
exercised it. The effort does not disappear; it shifts from producing to checking and
integrating what the AI proposes.

In this project, this is why the detector, which holds the course material, remained entirely
mine, while the AI was confined to what is not assessed. The cost exists nonetheless: I did not
learn PySide6, and I did not write the English version of this report myself. Checking also
requires knowing the subject: I could judge what the AI wrote in the report only because I wrote
the detector and ran the tests.

*References*
+ H.-P. Lee, A. Sarkar, L. Tankelevitch, I. Drosos, S. Rintel, R. Banks, N. Wilson, "The Impact
  of Generative AI on Critical Thinking: Self-Reported Reductions in Cognitive Effort and
  Confidence Effects From a Survey of Knowledge Workers", CHI 2025.
  #link("https://doi.org/10.1145/3706598.3713778")

= Documentation and resources

- OpenCV documentation: ArUco detection tutorial, `findHomography` and `warpPerspective`, colour
  space conversions, morphological operations, contours.
- Course material of labs 1 to 3 of [4EISA] Image Processing.
- Eurobot 2027 general rules (Moodle, course [4EOPE40] Robotics project), for the table and the
  camera height.
- PySide6 / Qt documentation (application), Typst (report), uv (Python project).
- scrcpy, on which `scrcam` is based.

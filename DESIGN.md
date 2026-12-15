# DESIGN.md: Health Multitool (redesign, approved; ships in v.0.10.0)

**Status: approved by the owner ("Yes, build it"); built in v.0.10.0.** The shared groundwork (tokens, light/dark
switching, fonts and icons, shared widgets, sidebar, Appearance in Settings and setup) and all 14 tool pages use it.
Values live in the one tokens file `core/theme.py`; this file explains the choices. The tiles: `docs/design/style-tile.png` (light) and `style-tile-dark.png` (dark), each with
a Spanish twin (`-es`), plus `style-tile-setup.png` (the new appearance step of the setup window), all made by
`tools/style_tile.py`. The owner asked for both modes, chosen at first start and in Settings → Appearance.

## Brief
- **Mode:** Operate (a working tool: scanability and standard controls lead).
- **Who and when:** the owner (and people they help) at a desk, when the internet feels slow or the computer acts up:
  mildly stressed, wanting a straight answer and one thing to do. Often a quick check, sometimes a 10-minute watch
  (latency) or a guided check (Slow internet). Windows desktop and Mac laptop; daylight and evening.
- **Primary action:** read the verdict, then do the one suggested thing (the page's primary button).
- **Uniquely true here:** every reading is judged against a healthy range by the app's own thresholds. A neighbouring
  tool (Task Manager, a speed-test site) shows numbers; this one says whether the number is fine and why.
- **Real content and ranges:** verdict sentences 25-60 characters (Spanish about 20 % longer); 4-12 rows per page;
  values from "12 %" to "9 GB free of 476 GB"; reasons up to about 110 characters; addresses and hostnames in mono.
- **Open questions only the owner can answer:** (1) Light vs dark is now the user's choice (default: follow the
  system); does each mode feel like the same app? (2) Is grouping the sidebar into Network / This computer OK (15
  tools after M9)? (3) Keep the family look with Audio Multitool, or let this app have its own?

## Direction
- **Concept (one sentence):** the app reads like a clear lab report from a calm doctor: a verdict at the top, every
  result next to its healthy range, flags only where something is off.
- **Signature move:** the *range strip*. Every measured row shows where the value sits on its scale, with the healthy
  part of the scale shaded and a tick in the row's status colour, like a blood-test result in a patient portal. It
  replaces today's neutral usage bars and makes "how far off" visible, not just "off".
- **Shell detail:** the selected tool in the sidebar is an accent tint on the rail, a 3 px light-petrol marker bar and
  full-strength (white, 600) text, the same rule in both modes (it never relies on "darker" or "lighter" than the rail).
- **References** (what each teaches; owner picks one as "closest"):
  1. **Patient-portal lab results (Epic MyChart, Apple Health records):** each result is shown with its standard
     range; a number line puts the value against that range. Teaches the signature move and the report tone.
     Evidence: Zikmund-Fisher et al., JMIR 2018 ("Graphics help patients distinguish between urgent and non-urgent
     deviations in laboratory test results"): number-line displays helped people judge how serious a result is.
  2. **A printed clinical lab report (Quest / LabCorp PDF layout):** columns Test | Result | Flag | Reference range,
     rules instead of boxes, bold only for out-of-range values. Teaches the table structure and the ruled-paper look.
  3. **Windows 11 Task Manager (2022 redesign):** left navigation pane with icons, Settings pinned at the bottom,
     dense tables, small live graphs. Teaches the shell and density; proves a standard Fluent-like shell reads as
     "system tool" to Windows users.
  4. **Tailscale admin console (machines list):** a light, table-first admin screen; status as a word, addresses in
     mono, one restrained accent. Teaches how calm a dense table can look.
  5. **Audio Multitool (owner's own app):** the 100 ms hover fade, button states, job/progress behaviour. Kept as the
     behaviour family, no longer as the colour family.
- **Mood and palette reason:** clinical and calm, like report paper under good light; one petrol accent for "act
  here"; the status colours do the only loud work.
- **Refuse (project-specific, on top of the design skill's list):** speedometer dials, RGB/gamer looks, invented
  health scores ("87/100"), filler intros, status shown by colour alone, green or amber as the accent, unicode
  glyphs (✓ ! ✕) as status symbols (today's badges use them; they become Lucide shapes), neon chart lines, cards
  around every section.

## What changes compared with today (v.0.6.1) and why
| Today | Proposed | Why |
|---|---|---|
| Dark graphite only, grey panels, one steel-blue accent | Light and dark modes (Settings → Appearance, default follows the system); light = warm-paper page + deep petrol rail; dark = graphite page + petrol rail; petrol accent in both | Owner: people who download it prefer either. The design skill: "a grey screen with one accent is the category default, not restraint"; the coloured rail gives the shell a committed colour in both modes. |
| Segoe UI / system font, sizes in pt × 4/3 on Mac | IBM Plex Sans (+ Plex Mono for data), sizes in px | Default system fonts are the top "AI-made" tell; Plex is an engineered, instrument-like face with tabular figures; px removes the Mac scaling hack. |
| Status = colour + unicode glyph + word, outlined | Status = tinted badge + Lucide shape (circle, triangle, octagon, dashed circle) + word | Shapes differ per state (colour-blind safe); no emoji/glyph icons. |
| Neutral grey usage bars | Range strips against the healthy range | The signature move: shows how far off a reading is. |
| Text-only sidebar, accent bar on the selected row | Icons + grouped sidebar (small-caps group labels, 28 px rows: all 15 tools + Settings fit in 557 px, so no scrolling at a 720 px window); selected row = accent tint + marker bar + white text | 15 tools after M9 need grouping and icons to scan; one selection rule for both modes. |
| Focus = accent border | Focus = 2 px petrol ring 2 px outside every button, only after a key press (never after a click) | Visible on the petrol button too (an inset white ring was not). |
Kept: verdict large top-left, colour + shape + word, the 100 ms three-step hover fade, no shadows/gradients/glow,
dense tables, QtCharts, drawn app icon (recoloured).

## Tokens (mirror of `core/theme.py`; values live there)
Both modes have identical keys (`PALETTES['light']`, `PALETTES['dark']`; a test checks this and every contrast pair in
both, via `contrast_failures(mode)`). Light values first, dark values in the next list.
- **Palette roles (light):** paper `#F6F5F1` (page), sheet `#FFFFFF` (buttons, inputs), rule `#DEDBD3`, rule-strong
  `#C3BFB5`, outline `#8C887F` (control edges, 3.2:1), ink `#1B2329` (14.6:1), ink-muted `#59636A` (5.6:1), ink-faint
  `#9AA0A4` (disabled only), rail `#1E2D35`, rail-text `#C5D0D5` (9.0:1), rail-muted `#8FA0A8` (5.2:1), accent
  `#1F5E73` (white on it 7.2:1), accent-hover `#184C5E`, accent-pressed `#123B49`, focus = accent.
- **Status (text on tint, 5.1-5.5:1; on paper 5.8-6.4:1):** good `#2D6A3E`/`#E2EEE4` circle-check; warning
  `#8A5300`/`#F6EAD2` triangle-alert; critical `#A3302A`/`#F7E0DC` octagon-x; limited `#56616A`/`#E6E8E9`
  circle-dashed. Status colours mean status only. The range strip's healthy band `#5A8A67` (3.1:1 on its track; charts use the soft `chart_band` `#CADDCF`) is the one borrowed use:
  it literally marks the "good" range.
- **Palette roles (dark):** paper `#161A1D` (graphite, from today's palette), sheet `#1F2428`, rule `#2C3237`,
  rule-strong `#3A4148`, outline `#6E777F` (3.8:1), ink `#E6E8EA` (14.3:1), ink-muted `#A3ABB2` (7.5:1), ink-faint
  `#5E666D`, hover `#2A3136`, pressed `#323A40`, rail `#16303A` (deep petrol, so the shell keeps its colour), rail-text
  `#B9C5CB` (7.9:1), rail-muted `#8A9CA5` (4.9:1), accent `#5FA8BF` (light petrol; dark text `#0D1A1F` on it, 6.6:1),
  accent-hover `#7DBBCE` (lighter on hover in dark), accent-pressed `#4B92A8`, range band `#4F8A5F` (3.3:1 on its track), chart band `#2A4632`.
- **Status (dark, text on tint 5.3-6.7:1; on paper 6.3-8.9:1):** good `#6CC487`/`#1C3324`; warning
  `#E5B04A`/`#3A2E14`; critical `#F0786B`/`#3F1F1C`; limited `#A7B0B8`/`#2A3036`. Same shapes and words as light.
- **Differences on purpose:** in dark the primary button has dark text on a light petrol fill (white on mid-petrol
  failed contrast) and its hover goes lighter, not darker. Everything else follows the same rules in both modes: the
  selected sidebar row (tint + marker + white text), secondary-button steps (rest outline -> hover fill + darker or
  lighter edge -> pressed stronger fill + ink edge), type, sizes, icons, layout. No glow, gradients or shadows.
- **New roles (both modes):** `outline_hover`, `outline_pressed` (secondary button edge per step), `rail_selected`
  (light `#334C57`, dark `#2D4F5B`; white on it 9.1 / 8.8:1), `rail_accent` `#7DBBCE` (marker bar, 6.7 / 6.5:1 on the
  rail). Light hover/pressed fills are now `#E9E6DF` / `#D9D5CB`; dark `#2C3339` / `#3A434A`.
- **Type:** IBM Plex Sans 400/500/600; IBM Plex Mono 400 for addresses, hostnames, paths and logs only. Scale (px):
  verdict 26/600, title 18/600, section 15/600, body 14/400, table 13/400, small 12/400, label 12/500. Tabular figures
  (`QFont.setFeature('tnum')`) for every number that changes.
- **Spacing:** 4 / 8 / 12 / 16 / 24 / 32 / 48. Page margin 32. Table row 36 (more with a reason line).
- **Sizes:** sidebar 228, nav row 28, control 32, badge 22, icon 16 (verdict icon 26), range strip 184 x 44.
- **Radius:** controls 5, badges 4, nav rows 0. **Shadows:** none. **Motion:** hover fade 100 ms in 3 steps (owner's
  rule); verdict change 180 ms cross-fade, ease-out, the one authored moment; nothing else animates.
- **Icons:** Lucide, one stroke weight (1.75), drawn in the role colour from SVG at runtime.

## Light and dark: the Appearance setting
- **Settings → Appearance** (a three-option choice, same control style as the language choice):

  | Key | English | Spanish (Mexico) |
  |---|---|---|
  | title | Appearance | Apariencia |
  | system (default) | System | Sistema |
  | light | Light | Claro |
  | dark | Dark | Oscuro |
  | hint under the choice | Follows your Windows or macOS setting. | Sigue la configuración de Windows o macOS. |

  The hint shows only while System is selected. The setting is stored with the others (`core/settings.py`, key
  `appearance`, values `system` / `light` / `dark`; an unknown value counts as `system`).
- **How System is detected:** `QGuiApplication.styleHints().colorScheme()` (Qt 6.5+), which reads the Windows
  "app mode" setting and the macOS appearance. `Qt.ColorScheme.Unknown` (or any failure) → light
  (`theme.resolve_mode()`). Linux is not a target.
- **Forced Light/Dark and the title bar:** call `styleHints().setColorScheme(Qt.ColorScheme.Light / Dark)` (Qt 6.8+;
  `Unknown` for System) so Windows and macOS draw the window title bar and native dialogs in the same mode.
- **Decision: switch live, no restart** (owner, via the mastermind). Choosing a mode, or the OS flipping while on
  System (`styleHints().colorSchemeChanged`), calls `ThemeManager.apply()`: `set_mode()`, `app.setStyleSheet(
  build_qss())`, `styleHints().setColorScheme(...)`, then emits `theme_changed` once. Cost: medium (about one extra
  step in the shell work) and only cheap if the rule below holds from the first redesigned file.
- **HARD RULE: never cache colours; ask the theme at paint/style time.**
  1. Widgets get colour only from the style sheet, through role properties (`role=`, `status=`, `nav=`, `choice=`).
  2. Custom painting (`RangeStrip`, legend keys, mini previews, the app mark) reads `theme.COLOURS[...]` /
     `theme.STATUS[...]` inside `paintEvent`, every time. No hex literals, no colour stored in a module constant, an
     attribute or a closure, no QColor/QPen/QBrush kept between paints.
  3. Things Qt bakes once (icon pixmaps on buttons, badges and nav rows; QtCharts pens, brushes and axis colours)
     are built by a `restyle()` method on their widget, called at build time AND on `theme_changed`.
  4. How a page subscribes: `ctx.theme.theme_changed.connect(self.restyle)` in its constructor (a Qt connection, so
     it disconnects when the page is deleted); `restyle()` rebuilds its icons/charts, then `self.update()`.
     Pages with nothing baked need no slot: the style sheet and `paintEvent` already follow the mode.
  5. A test switches light -> dark -> light on every page offscreen and compares a grab with a fresh build of the
     same page in that mode; any difference means a cached colour.
- **Why not restart like the language:** on System the OS can flip at sunset with the app open; a restart prompt for
  that would feel broken.
- **How pages ask for colours:** only through roles: QSS properties (`role=`, `status=`) for widgets, and
  `theme.COLOURS[...]` / `theme.STATUS[...]` read at paint or refresh time for custom drawing (rule above).

## Setup window: the appearance step (first start)
Picture: `docs/design/style-tile-setup.png` (left: as it opens, System chosen, Windows in light; right: after
clicking Dark, the setup window itself has switched: the live preview).
- **Where:** a new step 2, right after the language step and before the helper programs (which becomes step 3). After
  the language step, so these labels are already in the chosen language (the language step stays bilingual).
  Settings → Appearance changes it later (same three choices).
- **Layout:** title, three choice cards in a row, one small note, then "Step 2 of 3" with Back / Continue (primary).
  Each card: a drawn mini preview (pure painting from the two palettes: rail, verdict line, button, four rows; System
  is drawn half light, half dark), the name, one line of text. Selected card = accent border + tint + a check icon
  (not colour alone). Cards are checkable buttons (keyboard: Tab to the group, arrows/space to choose).
- **Default:** System. **Live preview:** choosing a card applies the mode to the setup window at once (the same
  `ThemeManager.apply()` the Settings page uses); nothing outside the app changes, so it is safe; Back/Continue keep
  the choice; closing the window early keeps System.
- **Texts** (setup `texts.py` / `texts_es_mx.py`):

  | Key | English | Spanish (Mexico) |
  |---|---|---|
  | APPEARANCE_HEADING | Choose how it looks | Elige cómo se ve |
  | system | System | Sistema |
  | system text (Windows) | Follows your Windows setting (now {mode}). | Sigue la configuración de Windows (ahora: {mode}). |
  | system text (Mac) | Follows your macOS setting (now {mode}). | Sigue la configuración de macOS (ahora: {mode}). |
  | system text (unknown) | The system setting cannot be read, so Light is used. | No se puede leer la configuración del sistema, así que se usa Claro. |
  | light | Light | Claro |
  | light text | Light pages, dark sidebar. | Páginas claras, barra lateral oscura. |
  | dark | Dark | Oscuro |
  | dark text | Dark pages and sidebar. | Páginas y barra lateral oscuras. |
  | note | You can change this later in Settings. | Puedes cambiarlo después en Configuración. |
  | STEP | Step {n} of {total} | Paso {n} de {total} |
  | BACK / CONTINUE | Back / Continue | Atrás / Continuar |
  `{mode}` is the word "Light"/"Dark" ("claro"/"oscuro"). The existing step texts stay as they are.

## Assets proposed (all GPL-3.0-or-later compatible)
| Asset | Version | Licence | Source | In the repo now |
|---|---|---|---|---|
| IBM Plex Sans Regular, Medium, SemiBold (TTF, unmodified) | release `@ibm/plex-sans@1.3.6` | SIL OFL 1.1 (Reserved Font Name "Plex": never subset or rename) | github.com/IBM/plex/releases | yes, `core/assets/fonts/` (packaged) |
| IBM Plex Mono Regular (TTF, unmodified) | release `@ibm/plex-mono@2.5.0` | SIL OFL 1.1 | github.com/IBM/plex/releases | yes, same folder |
| Lucide icons (21 SVGs) | `lucide-static` 1.91.0 | ISC (parts MIT, from Feather) | lucide.dev, npm `lucide-static` | yes, `core/assets/icons/` (packaged) |
The licence texts sit beside the files (`OFL.txt`, `LICENSE`). The implementation must add both to
THIRD-PARTY-NOTICES.md and ship them in the packaged app (`license` skill). Note: the fonts are full, unmodified
files on purpose; a subset (e.g. Fontsource's) would be a modified version under the Plex reserved name.

## Screens and states
| Screen | Purpose | States to build |
|---|---|---|
| Overview | verdict + every reading against its range | measuring (first second), all good, mixed (tile), sampling failed, limited rows, drive added/removed |
| Slow internet | guided check that ends in a verdict + what to do | ready, checking (row by row), cause found, all fine, cancelled, error |
| Latency | live chart + summary | idle, running, lost pings, no network, long run (1 h) |
| Speed test | run + history | helper missing (Limited), running, result, history empty / many |
| DNS, Traceroute, Public IP, Connections, Wi-Fi, Home devices | one tool each | idle, running, result, empty, error, limited |
| Disk health, Battery, Storage, Startup apps (M8, M9) | one tool each | as above, plus "no battery" |
| Settings (+ Advanced → Run tests, Appearance), setup window, error page | | default, focus, disabled, running tests, failed tests, mode switched live |
Every screen also: both modes, longest Spanish text, keyboard path, window at its 720 × 480 minimum.

## Components
- **Verdict block:** status shape icon (26 px) + verdict sentence (verdict type) + summary (body) + meta (small:
  "Checked 14:32:05 · updates every second"). No badge above it, no kicker. Primary button top-right of the page.
- **StatusBadge:** QFrame `status=<key>` with icon (14 px) + word; tint background. Reason = tooltip + accessible name.
- **Report table:** columns Status | Check | Result | Healthy range | Where it sits. Header 12/500 muted over a strong
  rule; rows separated by rules, no zebra, no boxes; the reason (small, muted) under the check name for non-good rows.
  Limited rows show no strip. Real tables (Connections, Traceroute, Home devices, Startup apps) use `tidy_table()`
  with the same header and rules. Narrow: under 860 px the range words go, under 640 px the strips go; columns come
  back only 32 px above a limit, and the page decides the table's width (no resize loop).
- **RangeStrip (184 x 44):** top line: the word "healthy" / "ideal" (12/500, ink) placed over the healthy END of the
  scale: left-aligned when lower is better (latency, lost pings, memory), right-aligned when higher is better (free
  space, Wi-Fi signal), centred for a band in the middle; so direction never depends on colour. Middle: track
  `range_track`, healthy band `range_band`, value tick 3 x 16 px in the status colour, clamped at both ends. Bottom:
  the scale ends with units (12 px muted, tabular), e.g. "0 %" / "100 % free", "−90 dBm" / "−30 dBm". Tooltip
  with the exact numbers. Needs per-check scale ends + units from each feature's logic (thresholds already exist).
  The row's reason line sits under Check..Healthy range, beside the strip, not below it.
- **Limited note:** an inline row under the table, no box or fill: dashed-circle icon + bold "Limited:" in the limited
  colour + what is missing and how to get it (body text) + a secondary action ("Install helpers") at the right. Shape
  and word sit on the first line when the reason wraps.
- **Drop-down:** flat, no button box; a Lucide-shape chevron in `ink_muted` (`ink_faint` when disabled), made as a
  small SVG per colour in the cache folder because Qt style sheets cannot tint an image.
- **Buttons:** primary (petrol, white text, 600) one per page; secondary (white, outline, 500); both 32 px high with
  an optional 16 px icon; states rest / hover (3-step fade) / focus (outer ring) / pressed / disabled. Secondary steps
  change fill AND edge each time: rest `sheet` + `outline`, hover `hover` + `outline_hover`, pressed `pressed` +
  `outline_pressed` (ink), so each step is visible in both modes.
- **Sidebar:** app mark + name; Overview and Slow internet on top; groups "Network" and "This computer" (12/500
  small caps, rail-muted, not collapsible); 28 px rows, 1 px apart; Settings pinned at the bottom; selected row =
  `rail_selected` + 3 px `rail_accent` marker + white 600 text and icon; hover = `rail_hover`; focus = 2 px white inset
  ring on the rail. Needs 557 px, so it fits a 720 px window without scrolling (480 px minimum window: it scrolls).
- **Chart (QtCharts):** no background, axis labels 12 px muted with tabular figures, grid in `rule`, healthy band as
  a soft area, line 1.6 px accent; lost pings at the top as warning triangles, ONE per run of consecutive lost pings,
  with a count label ("3 lost" / "3 perdidos", 12 px muted) when the run is longer than one; legend drawn as small
  keys, not glyphs ("Lost pings (count)").
- **Page states** (tile's third sheet, both modes): loading = page title "Checking your computer…" + thin accent
  progress bar + "Reading 3 of 8 checks" + rows marked "Checking…" in muted text (no spinner); empty = plain title
  ("Nothing scanned yet") + one sentence + the one primary action; error = critical shape + what went wrong in one
  sentence + what to do + one primary action ("Try again"). Same layout rules on every page.

## App-UI rules (from the design skill, applied here)
- One primary action per page; at most 4 choices at a decision point; group the rest.
- Standard controls only (buttons, tables with headers, tabs, inputs); no theme costume (no clipboard, no paper
  texture, no fake lab-form fields): "lab report" is type, palette, rules and the range strip, nothing more.
- Every number that moves shows recent history somewhere (chart or summary).
- Every error names the problem and the recovery in plain words; Limited always says what is missing and how to get it.

## Do / don't
- Do: colour + shape + word for every status; tabular numbers; mono only for addresses/hostnames/paths; one primary.
- Don't: shadows, gradients, glow, glass, cards around sections, side bars on boxes, dials, scores, emoji/glyph icons,
  green or amber as decoration, a second accent colour.

## Implementation order
1. Done (redesign foundation): fonts/icons in `core/assets/` (packaged, THIRD-PARTY-NOTICES.md); `core/theme.py` is the
   tokens file (old `PALETTE` / `STATUS_COLOURS` names kept for the old pages); `core/appearance.py` (live switch,
   focus ring); `core/widgets.py` (StatusBadge, VerdictHeader, RangeStrip, LimitedNote, Icon, themed_icon,
   style_chart); grouped sidebar; Appearance in Settings and setup step 2; `tests/test_theme.py`.
2. Done (v.0.10.0): every page (verdict header, report table with range strips, Limited note, page states, charts
   restyled on `theme_changed`). The `PALETTE` / `STATUS_COLOURS` aliases stay only for tests and can go later.
3. Done by the integrator: every page, Settings and setup rendered offscreen in light, dark and Spanish; no
   breakage found. Still the owner's call: mood, "looks AI-made?", Mac font rendering, the real title bar.

## Approvals
- Style tile approved by owner: **yes** (via the mastermind: "Yes, build it"); "looks AI-made?" answer: pending; closest reference: pending.
- Self-critique (after the owner's fix round): light 24/30, dark 25/30 (see the hand-over note). v.0.10.0: all pages
  built; offscreen renders checked by the integrator; the owner's look and the Mac rendering are still to come.

# DESIGN.md: Health Multitool (redesign proposal, DRAFT)

**Status: draft, waiting for the owner's style-tile approval.** Nothing here is built yet. The live look is still the one
in ARCHITECTURE.md section 7 and `core/theme.py`. Values live in the proposed tokens file `core/theme_next.py`; this
file explains the choices. The tile: `docs/design/style-tile.png` (English) and `style-tile-es.png` (Spanish), made by
`tools/style_tile.py`.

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
- **Open questions only the owner can answer:** (1) Is a light "paper" ground right for when you use it, or do you
  mostly use it at night next to dark apps? (2) Is grouping the sidebar into Network / This computer OK (15 tools after
  M9)? (3) Keep the family look with Audio Multitool, or let this app have its own?

## Direction
- **Concept (one sentence):** the app reads like a clear lab report from a calm doctor: a verdict at the top, every
  result next to its healthy range, flags only where something is off.
- **Signature move:** the *range strip*. Every measured row shows where the value sits on its scale, with the healthy
  part of the scale shaded and a tick in the row's status colour, like a blood-test result in a patient portal. It
  replaces today's neutral usage bars and makes "how far off" visible, not just "off".
- **Shell detail:** the selected tool in the sidebar is cut from the same paper as the page (an index tab), so where
  you are needs no extra marker bar.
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
| Dark graphite ground, grey panels, one steel-blue accent | Light warm-paper page, deep ink-petrol sidebar, petrol accent | The design skill: light/dark comes from the use scene and the mood ("doctor's report"), and "a grey screen with one accent is the category default, not restraint". The rail gives the shell a committed colour. |
| Segoe UI / system font, sizes in pt × 4/3 on Mac | IBM Plex Sans (+ Plex Mono for data), sizes in px | Default system fonts are the top "AI-made" tell; Plex is an engineered, instrument-like face with tabular figures; px removes the Mac scaling hack. |
| Status = colour + unicode glyph + word, outlined | Status = tinted badge + Lucide shape (circle, triangle, octagon, dashed circle) + word | Shapes differ per state (colour-blind safe); no emoji/glyph icons. |
| Neutral grey usage bars | Range strips against the healthy range | The signature move: shows how far off a reading is. |
| Text-only sidebar, accent bar on the selected row | Icons + grouped sidebar, selected row is a paper tab | 15 tools after M9 need grouping and icons to scan. |
| Focus = accent border | Focus = 2 px petrol ring 2 px outside every button | Visible on the petrol button too (an inset white ring was not). |
Kept: verdict large top-left, colour + shape + word, the 100 ms three-step hover fade, no shadows/gradients/glow,
dense tables, QtCharts, drawn app icon (recoloured).

## Tokens (mirror of `core/theme_next.py`; values live there)
- **Palette roles:** paper `#F6F5F1` (page), sheet `#FFFFFF` (buttons, inputs), rule `#DEDBD3`, rule-strong
  `#C3BFB5`, outline `#8C887F` (control edges, 3.2:1), ink `#1B2329` (14.6:1), ink-muted `#59636A` (5.6:1), ink-faint
  `#9AA0A4` (disabled only), rail `#1E2D35`, rail-text `#C5D0D5` (9.0:1), rail-muted `#8FA0A8` (5.2:1), accent
  `#1F5E73` (white on it 7.2:1), accent-hover `#184C5E`, accent-pressed `#123B49`, focus = accent.
- **Status (text on tint, 5.1-5.5:1; on paper 5.8-6.4:1):** good `#2D6A3E`/`#E2EEE4` circle-check; warning
  `#8A5300`/`#F6EAD2` triangle-alert; critical `#A3302A`/`#F7E0DC` octagon-x; limited `#56616A`/`#E6E8E9`
  circle-dashed. Status colours mean status only. The range strip's healthy band `#CADDCF` is the one borrowed use:
  it literally marks the "good" range.
- **Type:** IBM Plex Sans 400/500/600; IBM Plex Mono 400 for addresses, hostnames, paths and logs only. Scale (px):
  verdict 26/600, title 18/600, section 15/600, body 14/400, table 13/400, small 12/400, label 12/500. Tabular figures
  (`QFont.setFeature('tnum')`) for every number that changes.
- **Spacing:** 4 / 8 / 12 / 16 / 24 / 32 / 48. Page margin 32. Table row 36 (more with a reason line).
- **Sizes:** sidebar 228, nav row 32, control 32, badge 22, icon 16 (verdict icon 26), range strip 132.
- **Radius:** controls 5, badges 4, nav tab 7. **Shadows:** none. **Motion:** hover fade 100 ms in 3 steps (owner's
  rule); verdict change 180 ms cross-fade, ease-out, the one authored moment; nothing else animates.
- **Icons:** Lucide, one stroke weight (1.75), drawn in the role colour from SVG at runtime.

## Assets proposed (all GPL-3.0-or-later compatible)
| Asset | Version | Licence | Source | In the repo now |
|---|---|---|---|---|
| IBM Plex Sans Regular, Medium, SemiBold (TTF, unmodified) | release `@ibm/plex-sans@1.3.6` | SIL OFL 1.1 (Reserved Font Name "Plex": never subset or rename) | github.com/IBM/plex/releases | yes, `docs/design/assets/fonts/` (for the tile) |
| IBM Plex Mono Regular (TTF, unmodified) | release `@ibm/plex-mono@2.5.0` | SIL OFL 1.1 | github.com/IBM/plex/releases | yes, same folder |
| Lucide icons (22 SVGs) | `lucide-static` 1.91.0 | ISC (parts MIT, from Feather) | lucide.dev, npm `lucide-static` | yes, `docs/design/assets/icons/` |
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
| Settings (+ Advanced → Run tests), setup window, error page | | default, focus, disabled, running tests, failed tests |
Every screen also: longest Spanish text, keyboard path, window at its 720 × 480 minimum.

## Components
- **Verdict block:** status shape icon (26 px) + verdict sentence (verdict type) + summary (body) + meta (small:
  "Checked 14:32:05 · updates every second"). No badge above it, no kicker. Primary button top-right of the page.
- **StatusBadge:** QFrame `status=<key>` with icon (14 px) + word; tint background. Reason = tooltip + accessible name.
- **Report table:** columns Status | Check | Result | Healthy range | Where it sits. Header 12/500 muted over a strong
  rule; rows separated by rules, no zebra, no boxes; the reason (small, muted) under the check name for non-good rows.
  Limited rows show no strip. Real tables (Connections, Traceroute) use QTableView with the same header and rules.
- **RangeStrip:** track `range_track`, healthy band `range_band`, value tick 3 px in the status colour; clamps at both
  ends; tooltip with the exact scale. Needs per-check scales from each feature's logic (already has thresholds).
- **Limited note:** one row under the table on the limited tint: dashed-circle icon + plain sentence + a secondary
  action ("Install helpers"). Not a card, no side bar.
- **Buttons:** primary (petrol, white text, 600) one per page; secondary (white, outline, 500); both 32 px high with
  an optional 16 px icon; states rest / hover (3-step fade) / focus (outer ring) / pressed / disabled.
- **Sidebar:** app mark + name; Overview and Slow internet on top; groups "Network" and "This computer" (label 12/500
  rail-muted); Settings pinned at the bottom; selected row = paper tab; focus = 2 px white inset ring on the rail.
- **Chart (QtCharts):** no background, axis labels 12 px muted with tabular figures, grid in `rule`, healthy band as
  a soft area, line 1.6 px accent, lost pings as warning triangles at the top; legend drawn as small keys, not glyphs.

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

## Implementation order (for the later session; details in the hand-over note)
1. Move fonts/icons to `core/assets/` (paths via `core/paths.py`), add to packaging and THIRD-PARTY-NOTICES.md.
2. Replace `core/theme.py` with `theme_next.py` (keep names the pages use: `PALETTE`/`STATUS_COLOURS` aliases or update
   callers); load fonts at start-up; proxy style for the focus ring; token contrast test from `CONTRAST_RULES`.
3. `core/widgets.py`: StatusBadge (icon + word), RangeStrip, icon helper; then the shell (`app/window.py`: icons,
   groups, paper tab); then pages one by one, Overview first; Spanish texts for any new words (group names).
4. Screenshot every page in both languages offscreen, critique, owner look.

## Approvals
- Style tile approved by owner: **pending**; "looks AI-made?" answer: pending; closest reference: pending.
- Self-critique of the tile: 23/30 (see the hand-over note); polish gate not run (nothing implemented).

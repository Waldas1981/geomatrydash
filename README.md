# Aether Choir: Alien Mirror — a Geometry Dash level (.gdlvl)

**Download:** [`AetherChoir.gdlvl`](AetherChoir.gdlvl) — GD 2.209+ native level export format.
**Difficulty intent:** Demon (hard — **not yet playtested in-game, see QA log**).
**Length:** ~113 s of gameplay. **Objects:** 3,231.
**Song slot:** official track 1 is set in the file; swap in any 140 BPM Newgrounds track in the editor.

> ### How to import
> 1. Download `AetherChoir.gdlvl` (keep the extension — it is a text file containing
>    URL-safe base64; do not rename it).
> 2. In Geometry Dash **2.209 or later**, go to **Create → My Levels → Import** (bottom-left).
> 3. Select the file. "Aether Choir: Alien Mirror" appears in your created levels —
>    play it, or open it in the editor to retune, re-theme or set your own song.
>
> Older game versions (pre-2.209) cannot import `.gdlvl` natively. A `.gmd` copy can be
> made with a GDShare-compatible converter, but the level was authored against the
> 2.209 export structure, so 2.209+ is the supported target.

---

## Concept

An alien cathedral adrift over a nebula of ringed planets. You cross the
threshold court, thread a tight ship nave (with a fully upside-down stretch
where the controls invert), run the rose court and its inverted gravity-choir —
now finishing in a ceiling **triple** spike — drop into the ball-driven Gravity
Crypt, then hit the signature sequence: the **Alien Mirror** (orange mirror
portal flips the whole screen; you play the cube course in a mirrored world),
immediately stacked into **Stacked Selves**, a symmetrical dual where a second
upside-down cube plays the ceiling lane in perfect mirror of the floor lane.
A tight UFO drift and a fast-speed Choir of Glass finale close the level
under a violet dawn sky.

The visual language (v7 — rebuilt from YouTube glow/deco tutorials
(iLogistics' "Glow Styled Demon Level" series, read via transcripts) plus
the GD Creator School detail/gradient/background guides, then verified by
rendering with the real GD UHD sprite atlases (`tools/render_level.py`,
crops in `renders/`) and iterating on the PNGs): **stacked, depth-layered,
anchored — no floating shapes.** Back to
front: (1) deep sky — ringed planets, moons, fading clouds, stars, with
true GD 2.2 parallax (Lock-to-Camera Move triggers, mod 0.8, group 11);
(2) corner-glow nebula pools behind the skyline; (3) a mountain-ridge
layer of overlapping crystal peaks (group 13); (4) far silhouette towers
with lit windows and chain beacons (group 12); (5) mid towers with
crystal tips and arches carrying chain-hung lamps (group 14); (6) ground
crystals in obstacle-free gaps; (7) gameplay; (8) foreground crystal rocks
along/below the ground line (group 8, Lock-to-Camera mod −0.2 so they rush
past). Ground-anchored background layers deliberately stay world-locked:
render QA showed X-parallax there drifts section backgrounds into flight
corridors and breaks authored gap placement, so depth there comes from
value layering instead. **Gameplay solids are the game's own basic
squared block (ID 1)** — every solid cell uses the full squared hitbox,
tinted steel-blue (channel 1029) so the white frame + black-gradient
sprite reads as a calm framed block against the dark scenes, with solid
non-blending accent frames (1022–1025) on the player-facing tip/fixture
cells of stairs, platforms, ceilings, pillars and the end wall.
(Research note: the line/corner/pillar variant sprites 2/3/6/7 are sparse
grid tiles with transparent gaps — at 1-cell thickness they read as
wireframe holes, verified against the raw atlases — and their hitboxes
are edge-line segments, not full squares. The variant forms were audited
cell-by-cell in v6 testing, then replaced by uniform squared blocks:
every exposed face is solid by construction, and no jump-through geometry
is used anywhere in the level.) Additive glow channels (1015–1018) drive only
small lamps/crystals. **Detail pass (v7, from the tutorials):** every lamp
is now a glow-orb lantern — short anchored stub + hot solid core disc +
additive halo — replacing the old chain-hung diamond shapes (chains and
rotated-diamond primitives were the main "connected/cartoony" read).
Skyline towers are layered structures (3D offset silhouette, recessed
front panel, lit window grids, stepped caps, antenna beacons, base AO
pools) instead of flat slabs; flight corridors get paneled back walls
(seams, steel rivets, junction shadow strips) behind the flight path;
the backdrop adds huge low-contrast custom-background masses (channel
1030, palette-derived per section); ground gaps get tutorial-style
subordinate filler (low dark triangles, steel speckles, rare crystals);
planets gain crescent shading via sky-colour masking discs, and flight
pillars get faint additive halo outlines. The four glow channels breathe
via gentle beat pulses (+20%/−18% around the section base, rotating one
channel at a time). The ground line is derived brighter than the ground
body at every palette change. Animation is Move triggers only (planet
bob groups 1–4, foreground 8, parallax locks 8/11) plus the colour
pulses — the old lamp bob groups 6/7 were retired with the lamp redesign:
Rotate triggers on scattered groups were removed because in GD they orbit
objects around the trigger point. Palette re-lights per section (indigo →
teal ship → violet inverted sector → plum → violet crypt → magenta mirror
→ acid-green dual → emerald UFO → violet dawn finale).
## Blueprint (by column; 1 col = 30 units, ~0.096 s at 1× speed)

| # | Section | Mode | Cols | Time* | Gameplay | Look |
|---|---------|------|------|-------|----------|------|
| A | Threshold Court | Cube 1× | 16–178 | 0–17 s | Tight singles/doubles, stairs, pad over **5** spikes, platform+spike, 5-spike orb strip, wall-hop | Indigo night, cyan/amber windows, planets |
| B | The Nave | Ship 1× tight | 178–291 | 17–28 s | 9 pillars (3–5 blocks) in a 9-block corridor, 11-col spacing; **upside-down ship** cols 218–262 (yellow/blue gravity stacks); full-height exit gate | Teal/aqua, violet inverted sector, mirrored pylons |
| C | Rose Court + Gravity Choir | Cube 1× (+upside-down) | 308–532 | 28–51 s | Tight cube patterns, then yellow-gravity **ceiling run** (single → double → **triple** ceiling spikes rode upside-down), blue portals drop you back to flat ground | Plum/rose → violet |
| D | Gravity Crypt | Ball 1× tight | 532–633 | 51–61 s | 9 gravity flips every 10 cols in a 7-block corridor (floor/ceiling singles & doubles), ends on the floor | Deep violet crypt, lanterns |
| E1 | **Alien Mirror** | Cube (screen-mirrored) | 642–758 | 62–73 s | Orange(45)/blue(46) mirror portals: normal forward cube course (single, double, **triple**, pad, platform, orb, wall-hop) played in a mirrored world; flipped title text; 8-col runways absorb the flip animation | Magenta nebula, acid-mint accents |
| E2 | **Stacked Selves** | **Symmetrical dual cube** | 766–866 | 74–83 s | Dual portal (286/287): second upside-down cube on the ceiling lane; every obstacle mirrored (spikes incl. a triple, one protruding block pair); 14-col settle runway for the top icon | Acid-green sector, stacked lanes, chain lamps between lanes |
| F | Umbral Drift | UFO 1× tight | 878–984 | 85–95 s | 9 pillars (3–5 blocks) in an 8-block corridor, 11-col spacing, full-height exit gate | Emerald corridor, portholes, chain lamps |
| G | Choir of Glass | Cube 2× fast | 1006–1216 | 97–113 s | Tight fast singles/doubles/triple, stairs, pad over 5, platform, orb strip, wall-hop; end wall + End Trigger | Dawn amber |

\* at measured 1×/2× horizontal speeds; musical timing depends on the track you choose.
Secret coins (1329): Section A double-spike arc (col 135), mid-Nave (264),
finale pad arc (1069).

**How the two signature mechanics work (researched, not invented):**
- *Mirror portals* (GD Wiki / GD Creator School): the orange portal reverses
  the screen horizontally — you visually travel right-to-left, but real travel
  stays `+x` and obstacles are built forwards like any cube section. The
  ~0.5 s flip animation is absorbed by 8-column flat runways at both ends, and
  the section title is placed with flip-X so it reads correctly while mirrored.
- *Symmetrical dual*: the dual portal spawns a second icon with inverted
  gravity. Because both cubes respond to the same input, a vertically
  mirrored obstacle set (floor spike + flipped ceiling spike at the same
  column) is cleared by both icons with the *same* jump — the section is a
  solo cube course played twice at once, safe by symmetry.

**Deliberately excluded:** wave/robot/spider/swing segments. Their
non-symmetric physics (45° wave, instant teleport spider) cannot be made
robust without in-game iteration — including them blind would risk unwinnable
geometry. They are the first thing to add in the editor.

## Format & research

The file is a genuine GD 2.209 `.gdlvl`:

```
.gdlvl = base64url( gzip( plist XML ) )                 -- kCEK=4, gjver="2.0"
plist  = dict(k2 name, k3 base64 description, k4 level data,
              k5 creator, k8 song, k21=2 local, k23 length, k48 object count, ...)
k4     = base64url( gzip( "<kS38 header>;<obj>;<obj>;..." ) )
obj    = key,value,key,value,...   (1=id, 2=x, 3=y, 21=colour channel,
         57=groups (dot list), 155=colour_1_index, 6=rotation, 32=scale,
         128/129=scale X/Y, 4=flip X ...)
```

The `kS38` header token stream (colour channels + `kA*` start settings) and the
plist tail fields (`k101`, `k156`, `kI*`) are copied token-for-token from a real
in-game 2.209 export, then channel RGBs are retuned and channels
1015–1028 appended in the game's own entry format (1015–1018 blending
glow, 1019 slate, 1020 far silhouette, 1021 legacy fill, 1022–1025 solid
accents, 1026 foreground dark, 1028 ridge, 1029 steel block tint,
1030 custom-background deep mass; 1031 defined/reserved). Object IDs, trigger keys and
easing enums were verified against the published GD object schema
(GD Info Explorer data, as bundled by the `gdlvl.js` project) and the GD Docs
level resource; mirror/dual behaviour follows the GD Wiki (Portals) and the
GD Creator School editor guides. No existing creator's level was copied; all
placement is generated by `tools/generate_level.py`.

## Build & validate

```bash
python3 tools/generate_level.py   # writes AetherChoir.gdlvl + level_string.txt
python3 tools/validate_level.py   # independent decode + audit of the written file
python3 tools/test_gameplay.py    # hitbox-form audit + BFS physics autoplayer (240 Hz)
python3 tools/render_level.py level_string.txt --cols 16-72,178-228,770-850,1010-1090
```

`tools/render_level.py` renders PNG crops with the **real GD UHD sprite
atlases** (channel tinting, blending, scale/rotation/flips, z-order) so the
level can be visually QA'd headlessly; the crops in `renders/` were
produced and inspected this way. It needs a spritesheets directory
(`GJ_GameSheet*-uhd.png/.plist`, e.g. from a `gdlvl.js` clone — game assets
are not bundled; pass `--sheets`). Text objects, pulsing-shape animation
and per-object palette timing are approximated (pulsing shapes are drawn as
tinted vectors; BG/ground/line use the palette colour at the crop centre) —
renders approximate the in-game look but do not replace in-game testing.
`level_string.txt` is the decoded `k4` string for save-file tools.

## QA log — what was verified, and what still needs the game

Verified programmatically (generator assertions + standalone validator +
a third-party .gdlvl round-trip):

- [x] Container decodes: outer base64url→gzip→plist, inner `k4`→gzip→level string;
      re-encoding round-trips identical level data; `k48` == object count (3,231).
- [x] Every object's keys exist in its class schema (0 violations in two
      independent validators); no duplicate keys or duplicated solid objects.
- [x] All colour channels referenced by objects/triggers are defined in `kS38`.
- [x] Every Move trigger target group (1–4 planet bob,
      8 foreground rocks + lock, 11 sky parallax lock) exists
      and contains **decoration only** — animated/parallax triggers can
      never move gameplay objects (dual lanes and mirror section included:
      they carry no groups). No Rotate triggers are emitted (they would
      orbit scattered décor around the trigger point). Parallax locks touch
      only the deep-sky layer (mod 0.8) and below-ground-line foreground
      (mod −0.2), where drift is harmless by construction.
- [x] Spawn runway (cols < 14) is hazard-free; portal inventory audited
      (ship-in/out stacks, inverted-ship gravity stacks, ball in/out, UFO
      in/out, mirror on/off, dual on/off, ceiling gravity stacks, fast portal).
- [x] Spacing audit: minimum edge-to-edge gap between ground-spike groups in
      cube sections is 8 columns; flight sections keep ≥3 blocks clearance
      with 10–11-column obstacle spacing; dual obstacles are mirrored pairs;
      mirror section has 8-column flat runways at both flip portals.
- [x] Visual audit (render-verified): the level was rendered with the
      real GD sprite atlases (`tools/render_level.py`, crops in `renders/`)
      and iterated from those PNGs across multiple rounds — not from
      schematic diagrams. Bugs caught by looking at renders include: dual
      floor spikes embedded inside the floor blocks (fixed to row 1 in v4);
      a skyline behind the UFO corridor (removed in v4); additive glow used
      as block fill blowing out (v4), block-set frames too thin/dark reading
      as wireframes and glow pools bleeding into corridors via parallax
      (fixed in v5). Foreground rocks sit at/below the ground line where
      they cannot overlap gameplay. Deterministic build: repeated runs
      produce byte-identical `.gdlvl` (sha256 verified); third-party
      `gdlvl.js` parse + `validate()` + round-trip: 0 problems.
- [x] **Hitbox-form audit + physics simulation (v6, `tools/test_gameplay.py`):**
      every solid was mapped to its GD hitbox form (squared / line / corner /
      connection / pillar-top / pillar-length, per the GD Wiki form table)
      and every exposed face checked for a matching segment. This caught
      two real bugs in earlier builds: (1) the inverted-cube ceiling run's
      gravity portals were **swapped** (blue-normal at entry, yellow-inverted
      at exit — the section was impossible); now yellow-in/blue-out.
      (2) Line/corner/pillar variant cells on ceiling-run ends lacked a
      bottom segment (the face an inverted player rides on). Final fix:
      all 805 solid cells use the full squared block (ID 1), so no cell can
      be passed through from below/side and no spike core intersects a
      solid. A BFS autoplayer at 240 ticks/s with community-measured GD
      physics constants (jump/gravity/terminal velocity, pad/orb impulses,
      ball gravity & flip impulse, spike hazard cores) then confirms a
      surviving input line for **every cube stretch** (Sections A, C incl.
      the gravity ceiling run parsed from the level's own portals, E1
      mirror, G finale at 2×) and the **ball stretch** (D). Ship/UFO flight
      is covered by the static clearance audit, not simulated (thrust
      curves). The sim is a model, not the game — see caveats below.
- [x] **Decoration rebuild from video tutorials (v7):** techniques taken
      from iLogistics' YouTube glow tutorials ("How to build a Glow Styled
      Demon Level", "Feature Worthy GLOW Style Tutorial", "EASY GLOW Style
      Tutorial" — transcripts read in full) and the GD Creator School
      detail/gradient/background guides, then applied to every decoration
      system and verified by re-rendering all crops. Changes: chain+diamond
      lamps replaced by anchored glow-orb lanterns everywhere (corridors,
      arches, gates, pylons, beacons, dual mid-lane); flat tower slabs
      rebuilt as layered structures (offset 3D silhouette, recessed panel,
      window grids, stepped caps, antenna beacons, AO base pools);
      corridor back walls paneled (seams/rivets/junction shadows);
      palette-tinted custom-background masses; subordinate ground filler;
      crescent-shaded planets; pillar halo outlines; gentle glow-channel
      pulses. Render QA caught and removed two failed experiments
      (full-strength wall light-wash slabs, hard-edged veil diamonds) and
      one renderer bug (vector shape sprites were inset, shrinking scaled
      shapes in renders — fixed in `tools/render_level.py`; the level data
      itself was verified flush-correct against the generator math).
      Gameplay solids/portals/spikes are byte-identical in placement to
      v6: the physics sim tick counts are unchanged. Object count grows
      2,040 → 3,231 (decoration + pulse triggers only).

**Not verified — needs in-game playtesting in GD 2.209+ (read before publishing):**

- [ ] **Beatability of the hard timings.** Triple spikes (floor, ceiling and
      fast-speed), buffered recoveries, the tightened ball flips (every
      10 cols in a 7-block corridor) and the 4-block-clearance ship/UFO
      pillars are built to community-standard geometry and every cube/ball
      stretch is now verified solvable by the 240 Hz BFS physics simulation
      in `tools/test_gameplay.py` — but the sim is an axis-separated
      approximation (segment-thickness and ball mid-air rules modelled, not
      measured in-engine), ship/UFO flight is only statically audited, and
      **this level has not been played in Geometry Dash.** Verify in
      practice mode first.
- [ ] **Mirror portal pair behaviour** in 2.209 (orange 45 → blue 46 un-flip,
      transition length, and whether the flip-X title reads correctly).
      Practice-mode the Alien Mirror section separately before a full run.
- [ ] **Dual entry/exit feel:** 14-column settle runway for the ceiling icon
      after the dual portal, and exit-portal behaviour while the floor icon
      rolls (exit restores to player 1's gravity — the floor lane).
- [ ] **Inverted ship stacks** (rows 1/3/5/7 at cols 218 & 262): if a stack is
      ever missed at extreme corridor heights the pillar geometry is
      symmetric, so the section stays beatable — only the controls differ.
      Confirm the flip points feel fair; move stacks ±2 cols in the editor
      if the read is late.
- [ ] Music sync: section/palette changes sit on phrase boundaries for a
      140 BPM track, but the shipped song slot (official track 1) was not
      aligned beat-by-beat. Nudge triggers in the editor to your track.
- [ ] Performance on low-end devices (3,231 objects is moderate; pulsing/
      glow decoration is the main cost).
- [ ] Screenshot every section in-game at play zoom and compare against
      `renders/` (atlas renders approximate GD: pulsing animation, text and
      camera framing differ; the renderer simulates parallax shifts for the
      sky/foreground lock groups only). Verify the Lock-to-Camera parallax
      (duration −1, re-fired per section) behaves per-layer in practice
      mode; if drift looks wrong, delete the group-8/11 lock triggers at
      cols 26/318/662/1032 in the editor — everything else is unaffected.

## File map

| File | Purpose |
|------|---------|
| `AetherChoir.gdlvl` | **The level.** Import into GD 2.209+. |
| `tools/generate_level.py` | Deterministic generator (stdlib only) with built-in audits. |
| `tools/validate_level.py` | Standalone validator/auditor for the shipped file. |
| `tools/test_gameplay.py` | Hitbox-form audit + BFS physics autoplayer (240 Hz GD constants). |
| `tools/render_level.py` | Real-sprite PNG renderer (GD UHD atlases) for visual QA. |
| `renders/` | Atlas-rendered section crops used for the visual audits (v7 current). |
| `level_string.txt` | Decoded inner level string (k4 content). |

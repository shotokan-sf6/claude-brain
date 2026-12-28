# frame_data

Per-character reference data the analyzer reads. What ships here is SHOTOKAN's own: measured from replay captures or
marked by hand.

| File | What | Where it comes from |
|---|---|---|
| `<char>.json` `reach`, `reach_vs_move` | contact distance per ground normal: `[90th percentile, max, contacts]`, capture units (2 units = 1 training-room square); `reach_vs_move` counts only hits on an opponent who was attacking | `whiff_reach.py`, from the captures |
| `<char>.json` `cancel` | `[times something followed the button in a combo route, times it was a Drive Rush cancel, special or super]` | `cancel_measure.py`, from sf6.db combo routes |
| `<char>.json` `aliases` | analyzer move label -> input (`"Spiral Arrow": "236?K"`; `?` takes L / M / H from the label, OD doubles the button) | SHOTOKAN's name mapping |
| `<char>.json` `poke_class`, `sweep`, `slide` | hand marks: which mediums are pokes, which moves are sweeps and slides | set by hand |
| `<char>_boxes.json` | hit / hurt / throw boxes per move | `box_probe.lua` in training mode |
| `projectile_speeds.json` | projectile flight per character and action | `projectile_speeds.py`, fitted from the captures |
| `startup_measured.json` | startup per move label: the 10th percentile of the first-hit frame of the combos it opened (3+ combos) | `cli.py punish backfill`, from the captures |
| `movement_measured.json` | approach movement per character (T-106): `walk` [forward walk speed, units per frame, games], `dash` [forward dash frames, distance, dashes], `rush` (raw Drive Rush from a Drive Parry: `lead` parry frames, `first` rush frames before an attack, `travel` units per rush frame, `n`); the block-punish check's "with movement" windows | `cli.py punish backfill`, from the captures |
| `whiff_front.json` | learned hurtbox fronts of whiffed moves (T-137): `fronts` {character: {move: [front in units from the centre, punished whiffs]}}, the 20th percentile of distance at the window start minus the punishing button's box reach, floored at 0.40 (the standing body), 5+ punished whiffs; the whiff-punish reach check uses it for a whiffer whose box library doesn't hold the move, when the punisher has one | `cli.py whiffs learn`, from sf6.db's punished whiff_windows |
| `move_frames.json` | our move property reference (T-114): per character, patch and move id (the game's action id), the input, our label, kind, strength / OD and measured fields: startup, active (from the meaty spread), total and recovery (on contact; `total_whiff` / `recovery_whiff` on whiff), block / hit advantage as the normal value (a clean hit on the first active frame; `varies` 'height' for air normals, 'spacing' for specials with the typical value and the best case; counter hit, punish counter and Drive Rush by the `formula`, T-128), damage (the normal damage; counter hit and punish counter by the `damage_formula`, 1.2 times, T-130) and starter scaling, Drive damage / gain, super gain, hitstop, knockdown advantage, reach, the cancels players used; each with samples `n`, agreement, range `lo` / `hi`, and the marks `few` (few samples), `carried` (from an older patch) and `changed` (the patch notes changed it, not re-measured). Fields that disagree with the internal cross-check are left out (`gate`). Invincibility and boxes: not measured yet; active and strike recovery where the samples miss an active frame | `cli.py frames build`, from the captures (`move_obs` in sf6.db) |
| `action_ids.json` | the move id map per patch and character: action id -> strength (the Classic input vote), OD (2-bar drain), button, status (`pure` / `shared` / `od` / `unknown` / `part`) and the counts; the analyzer takes special strengths from it (T-117) | `cli.py frames build` |
| `patch_moves_<patch>.json` | the moves a patch's notes changed, matched to move ids and checked by hand (`checked`); `marks: false` keeps an entry from marking its moves changed | `cli.py frames patchmap` (a draft), then by hand |

## Not shipped

`capcom\<char>.json` (T-186): Capcom's official frame data (streetfighter.com, read through a browser and built by
`cli.py framedata capcom-build`), every value with its raw text. Kept on the PC that builds it, never in the repos: the
folder doesn't ship. The tools read it for guard types (Capcom first, then FAT) and as the second step of the frame data
lookup (our measured values first, then Capcom, then the wiki).

`fat\walk_speeds.json` (T-189): forward and back walk speed per character from the FAT app's data, read by the neutral
training drill to keep the dummy at its distance. Without the file the drill uses 14 frames forward and 21 back. To add
your own: `{"source": ..., "date": ..., "walk": {"Ryu": {"fwd": <units per frame>, "back": <units per frame>}}}`.

Block advantage, startup / active / recovery, hit advantage, the "whiffs on crouchers" notes, invincibility and the guard type come from
the SuperCombo wiki (directly, or through the FAT app's data). SHOTOKAN uses them internally but doesn't redistribute
them: the wiki shows no content licence, and we respect the work of the people who wrote it. `move_frames.json` is the
measured replacement (T-114). Since T-188 the analyzer reads every frame value in the order our measured value
(`move_frames.json`, not few samples), then Capcom's (where `capcom\` exists), then the wiki fields, so a copy with
`move_frames.json` fills startup, active frames, block and hit advantage wherever we have measured them. Which moves get
a whiff-punish window still comes from the `frames` keys, and a copy of the tools without these fields:

- runs without errors, but the checks that need these values are thinner:
  - whiff-punish windows aren't found (they need the whiffed move's startup and active frames, `frames`);
  - in oki and pressure strings the button after a blocked one is `unknown startup` instead of frame trap or gapped,
    and whether a blocked button was plus uses the advantage measured from the capture only;
  - block-punish windows use the advantage measured from the capture (known for nearly all punished windows) with no
    fallback;
  - combo routes' first links aren't checked against hit advantage, and no route is marked standing only;
  - wake-up reversals aren't classed by invincibility (they read as unknown), and the reversal economy's super
    eligibility and insurance stay uncalibrated;
  - pokes: a medium at -10 or worse on block isn't moved to "other" (no block advantage to see it);
  - the minus-light throw check assumes a 4-frame jab;
- uses `startup_measured.json` for punish starters where the wiki's startup would have been used.
- leaves every combo starter's guard type unknown (`hits.starter_guard` NULL), so the low- and overhead-started combo
  counts read 0 (`guard`: low / mid / overhead / throw / none per input, the first hit's, with a jump flag for air moves;
  built by `cli.py guard build` from the FAT app's `atkLvl`, T-173).

## Adding your own values

The analyzer reads these keys from `<char>.json` when they are there. Fill them from a source you are allowed to use
(your own lab notes, or a frame data source whose licence allows it):

```json
{
  "block_adv": {"5MP": -1, "2MK": -5, "236LK": -12},
  "frames": {"5LP": [4, 3, 7], "2MK": [8, 3, 18]},
  "hit": {"5LP": [4, 5, false, "Chn Sp SA"]},
  "stand": {"whiffs_crouch": [], "whiffs_crouch_partly": [], "forces_stand": []},
  "invuln": {"SA1": true, "SA2": false, "SA3": true, "CA": true}
}
```

- `block_adv`: block advantage by input (normals as `5MP`, specials as their input, `236LK`; OD doubles the button).
- `frames`: `[startup, active, recovery]` for ground normals and throws (`LPLK`).
- `hit`: `[startup, hit advantage (null on a knockdown), knockdown, cancel column]` for ground normals and target combos.
- `stand`: moves that whiff on crouching opponents, partly whiff, or force a stand.
- `invuln`: per super level, true when it beats a meaty from frame 1; `invuln_moves` (per special and super: frame
  ranges of full / strike / throw / projectile / air invincibility, armor, counters) is built by `cli.py invuln build`
  from a FAT `SF6FrameData.json` you download yourself.
- `guard`: per input, `{"guard": "low", "hits": "L*H", "name": ..., "jump": true}` (the first hit's guard: low, mid,
  overhead, throw, none; `jump` for a move done in the air), built by `cli.py guard build` from the same FAT file (T-173).

Keep your additions in your local copy; `code sync` strips these keys from anything it copies to a public repo.

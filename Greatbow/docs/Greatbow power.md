# Controlled Guild greatarrow damage trial

**Keep the increase experimental.** The trial's median hit rose from 48 to 51 HP, but the hunter missed twice more across the same 21 launches. Direct damage per quest minute barely changed. All six new attempts and all six historical controls ended on the third faint, leaving no clear times to compare.

| High Rank Diablos, six hunts each | Range control | Power trial |
| --- | ---: | ---: |
| Plants / releases / Diablos hits | 26 / 21 / 17 | 23 / 21 / 15 |
| Releases per plant | 80.8% | 91.3% |
| Hit rate | 81.0% | 71.4% |
| Precision hits / releases | 14 / 17 | 13 / 18 |
| Standard hits / releases | 3 / 3 | 2 / 3 |
| Exhausted hits / releases | 0 / 1 | 0 / 0 |
| Median immediate damage per hit | 48 | 51 |
| Mean immediate damage per hit | 58.2 | 63.6 |
| Total direct damage | 990 | 954 |
| Quest minutes | 47.53 | 45.70 |
| Direct damage per quest minute | 20.8 | 20.9 |
| Net Diablos HP lost per quest minute | 20.9 | 21.0 |
| Median individual hunt net rate | 22.3 | 16.5 |
| Hunter HP lost per minute in the same area | 181.8 | 167.6 |
| Releases followed by HP loss within two seconds | 8 / 21 | 12 / 20 |
| Quest clears | 0 / 6 | 0 / 6 |

## What changed

| Completed Guild shot | Control motion value | Trial motion value | Change |
| --- | ---: | ---: | ---: |
| Standard or queued | 180 | 190 | +5.6% |
| Precision | 185 | 195 | +5.4% |
| Ordinary overdraw before strain | 190 | 200 | +5.3% |
| Exhaustion | 132 | 132 | Unchanged |

The native tests confirmed the 24-tick plant, 120-tick draw and unchanged recovery. The hunter remains locked for the full 4.8 seconds at 30 Hz. There was zero measured root or planted-tip drift on the 22 trial pulls with multiple pose samples. One other plant lacked enough samples for a drift measurement. All 23 matched Guild contact fixtures increased at fixed attack, while the Adept control was unchanged.

The observed 9.3% increase in mean damage per hit includes different body parts and combat rolls. The two groups did not encounter identical attacks or hitzones. Four trial hits were confirmed on foot groups and none on the tail group, compared with two and one respectively in the control. Two hits per group lacked part confirmation. One trial arrow hit a different actor and counts as a Diablos miss. Direct damage excludes four unassigned HP in the control and seven in the trial. One trial release lacked a complete two-second post-shot window.

## Trial runs

| Run | Plants | Releases | Hits | Direct HP | Net HP |
| --- | ---: | ---: | ---: | ---: | ---: |
| E | 2 | 1 | 1 | 89 | 92 |
| K | 3 | 2 | 1 | 102 | 105 |
| L | 4 | 4 | 2 | 102 | 102 |
| H | 5 | 5 | 4 | 228 | 228 |
| I | 4 | 4 | 2 | 140 | 140 |
| J | 5 | 5 | 5 | 293 | 294 |

Four startup attempts stopped when the previous Feedback module declined the new image. Two more recordings failed when the drive filled, before any recorded draw in their last available samples. Fresh isolated attempts replaced them. The table includes every complete, validated trial. The disk failures and the reduced number of concurrent instances during recovery make wall-clock comparisons less precise.

**Next test.** Hold weapon power fixed and measure the time the hunter spends in range, ready to fire, with a clear shot. The trial produced fewer than one launch every two quest minutes. A comparison across more hunts, with and without the positioning step, would help separate missed firing opportunities from poor shot placement before deciding on a permanent buff.

## Scope and controls

The optional `power` profile starts from the same Guild precision rules as the [Range control](Greatbow%20range.md). A queued input still waits for the entire plant and draw. The trial adds ten motion points to ordinary completed Guild greatarrows, including buffered releases and overdraw. The bonus tapers after 60 hold ticks and reaches zero at exhaustion. Special techniques, Arts, exhausted releases, coatings and other Hunter Styles retain their existing behavior. This is a test build. It does not change the default game or installer.

The control binary was rebuilt and matched the earlier image byte for byte. The trial uses the existing compact assembly return sequence to fit the resident code limit. Its test-only Feedback module recognizes the new native image by exact size and SHA-256. The same 15-degree-per-second pivot remains in force. The native checks exercise two load addresses, movement lock, contact, fatigue and recovery. Matched synthetic contact fixtures isolate shot power before live hitzones and other damage modifiers. They are separate from actual HP removed in the hunts.

The historical control and new trial each use six isolated starts of Village High Rank quest 1002 with a freely moving Diablos. Both use the same Range gamepad controller, recorder, level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, Arts and 50 Power Coatings Lv1. Monster behavior and starting HP vary. Quest minutes include travel and returns from camp. Post-shot loss is measured over two seconds after each launch. The audit checks native release counts against launch and contact records and matches motion values at impact even when contact follows recovery.

## Reproduction

The [audit data](Greatbow%20power.json) includes native fixtures, build identifiers, release histories, positioning, health and exclusion records. Saves and private game captures remain local. Build the separate `precision` and `power` profiles with `tools/build_tonfa_native.py --greatbow-balance`, run the native validator for both and use the trial-enabled Feedback build with the Range recorder. Keep the validation reports in the trial folder under each profile's name.

```sh
python -B tools/audit_greatbow_power.py <diablos-range> <diablos-power> report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```

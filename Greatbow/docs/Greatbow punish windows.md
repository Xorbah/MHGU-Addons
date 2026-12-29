# Greatbow v0.2.0 | Choosing when to plant

**Keep the slow draw and damage as they are.** Waiting for a recovery helped the test hunter finish a higher share of its draws. It gave up enough shooting opportunities to land fewer arrows overall. The results support choosing openings by monster and move. They do not establish that the Greatbow needs a damage change.

## Freely moving High Rank targets

Each controller faced the same five Village quests twice for 90 seconds apiece. A hit means a released Greatarrow made at least one native contact with the quest target. All zero-shot and zero-hit runs count.

| Controller | Plants | Interrupted | Released | Hit target | Hits per plant | Monster HP lost | Hunter HP lost | Faints |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous, frequent replants | 40 | 23 | 17 (42.5%) | 11 | 27.5% | 844 | 1,404 | 8 |
| Deliberate openings | 16 | 4 | 12 (75.0%) | 7 | 43.8% | 338 | 1,176 | 9 |

The deliberate hunter finished more draws per attempt but landed 7 of 12 releases (58.3%) compared with 11 of 17 (64.7%). Five of ten deliberate trials recorded no hit. The previous controller had four such trials. Lower incoming HP loss did not translate into fewer faints.

| Target | Previous plants / releases / hits | Deliberate plants / releases / hits | Previous → deliberate monster HP lost |
| --- | ---: | ---: | ---: |
| Rathian | 13 / 8 / 5 | 3 / 2 / 1 | 509 → 40 |
| Glavenus | 8 / 1 / 1 | 5 / 4 / 3 | 32 → 125 |
| Diablos | 3 / 1 / 1 | 2 / 2 / 0 | 52 → 0 |
| Rajang | 4 / 0 / 0 | 2 / 0 / 0 | 0 → 0 |
| Valstrax | 12 / 7 / 4 | 4 / 4 / 3 | 251 → 173 |

The monster often started another attack during the draw. All 16 deliberate plants started from an estimated late attack recovery. At ten of the 12 releases the monster was already in another attack motion. The two remaining arrows both missed Diablos during motion `6:0`. Rajang interrupted both plants. Glavenus was the clearest improvement.

The pressure baseline combines five [archived revised-build runs](Greatbow%20brace%20retest.md) with five fresh repeats. They landed 2 and 9 arrows respectively. The two deliberate sets landed 3 and 4. The same quests can produce different monster HP, behavior and time lost to faints. Gross HP loss includes incidental damage and does not subtract recovery (117 monster HP in the baseline, 40 in the deliberate set). These short samples cannot establish clear times, player DPS or a weapon ranking.

## Waiting for the attack animation to end

A separate pass required a transition out of the attack motion before pressing R. Across five more freely moving 90-second openings, the hunter planted 13 times, released six arrows, landed three and fainted twice. All 13 decisions followed confirmed attack endings. No knockdown was requested or observed in these five runs.

| Target | Plants | Released | Hit target |
| --- | ---: | ---: | ---: |
| Rathian | 0 | 0 | 0 |
| Glavenus | 2 | 1 | 1 |
| Diablos | 4 | 4 | 2 |
| Rajang | 3 | 1 | 0 |
| Valstrax | 4 | 0 | 0 |

Diablos was the promising exception. Both hits came after transitions to motion `2:3`. Valstrax interrupted all four plants. With one run per target this is a lead for testing, not a reason to require a full animation change on every monster.

## Knockdowns and post-attack shots

**Natural Great Maccao trips.** Three separate 120-second Village 206 trials allowed one opening shot each to engage Great Maccao. Two Greatarrows knocked it off its tail during those trials. The third trial produced no qualifying down. Each confirmed reaction lasted about 11.3 seconds. The hunter planted 2.73 and 2.67 seconds after the trips started and released with about 3.7 and 3.8 seconds remaining. Neither arrow hit. One separate pressure run landed a shot while Great Maccao was down. The sample is too small to distinguish aim, terrain and prone hitbox effects.

| Great Maccao decision | Plants | Releases | Hits |
| --- | ---: | ---: | ---: |
| Initial engagement, excluded from punish counts | 3 | 3 | 3 |
| Late attack recovery | 18 | 15 | 9 |
| After the attack animation ended | 13 | 11 | 1 |
| Confirmed knockdown | 2 | 2 | 0 |

**Controlled Rathian timing check.** In one separate 90-second Village 807 run, the recorder requested six standard knockdown reactions. The hunter waited for each reaction to begin. All six full draws hit during the same down, with 1.44–2.11 seconds of the observed reaction remaining. Rathian recovered on her own after each one. This checks timing against a large downed target. It says nothing about how often a player can cause a knockdown. No monster commands were used in the other trials.

**Next test.** Keep late recovery available. Check where the Greatarrow passes relative to a prone Great Maccao, test the `2:3` transition on Diablos against planting earlier, and compare a small set of high-confidence Rathian follow-ups against the current rules. Repeat those cases before making any changes to weapon power.

## Controller and verification

The [test hunter](../tools/greatbow_punish.py) observes monster motions and position, sidesteps or rolls during threats, and uses ordinary stick, draw and Brace inputs. It uses one opening at most once. A new attack, lost target, stale sample or expired opportunity clears a pending recovery. Brief flinches and roars do not qualify as knockdowns. Recovery timings are estimates in elapsed seconds for these quests. They are not universal animation data.

- Observe motion every sample, including during a plant. Call `choose` when free to act, `guard` while planting or drawing, and use the existing limited pivot. The ordinary attack gate requires a known move, a slowdown to at most 320 cm/s over at least 0.12 seconds, range of 250–1,450 cm, vertical separation at most 155 cm, at least 380 internal stamina units and 35 HP. The hunter can also act during the first neutral motion after the attack for up to 1.2 seconds in High Rank.
- For the separate attack-end test, the recorder waited 0.06 seconds and checked again whenever the weapon was drawn and `planner.opening(now) == "follow-through"`. This withheld early inputs. The test used the same controller file and weapon.
- Knockdowns require a continuous confirmed species-specific reaction. The input window starts 0.08 seconds into the reaction and closes at 1.7 seconds for Rathian or 5.3 seconds for Great Maccao. The reader checks for contact before that same down ends. A gap, area change or second knockdown cannot extend it.
- All trials used isolated saves, Guild style, a Lv 3 Petrified Greatbow with 84 attack and 80% affinity, Lv 6 Neset gunner armor, 100 starting HP and no coating. Tests used the revised Brace combat image with SHA-256 `624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be`.
- The standard 0.8-second plant and 4-second draw were unchanged. Median measured plant-to-release time was 4.812 seconds for pressure and 4.797 seconds for deliberate attacks. All 55 rendered releases using the new controller, including the separate probes, showed zero boot displacement and at most 0.0005 cm of tip deviation. The pivot and weapon damage code were unchanged.

[Measurements and shot timings](Greatbow%20punish%20windows.json) · [Offline reader](../tools/audit_greatbow_punish.py) · [Decision tests](../tests/test_greatbow_punish.py) · [Replay tests](../tests/test_greatbow_punish_audit.py)

To rebuild the measurements with the local field recorder captures, pass the revised Brace directory and this test directory to `python tools/audit_greatbow_punish.py verified punish --output report.json`. The reader requires the full trial grid and adjacent game logs. Saves and raw logs are local to the test machine.

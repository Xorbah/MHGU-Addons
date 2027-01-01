# Greatbow v0.9.0 combat audit

**Freeze the combat values for player review.** The first six automated High Rank hunts averaged 38.84 net monster HP per quest minute, close to Hammer's 40.41 in the archived comparison. Every hunt ended on the third faint. This is evidence of improved output under the automated controller. Clear times and player balance remain unverified.

## Combat changes

* A held left or right input now moves up to 384 game units after launch, up from 256. Travel increases from 16 to 24 units per simulation tick over the same 16-tick window. Releasing the stick, a reaction or an incompatible follow-up can shorten it. No invulnerability was added.
* Greatarrow raw power increases by 25% before critical rolls, hit zones, Pierce distribution and coating modifiers. Power rounds once before the Pierce split. The same calculation covers full, emergency, exhausted and Hunter Art projectile contacts. Base attack, elemental values, coating buildup, melee motion values and fixed secondary effects are unchanged.
* All 55 Greatbow forms receive 10 additional percentage points of native affinity at every level. The test hunter's level 3 Petrified Greatbow read 99 attack and 90% affinity, previously 99 and 80%. Dreadhorn goes from −30% to −20%. The game still rolls criticals and applies its usual limits. The recorder does not independently classify every critical roll.
* Standard full charge still takes 90 ticks or 3.0 seconds. The existing 45-tick emergency threshold, final 30 ticks of hyper armor, pivot and planted movement lock are unchanged.

## Damage comparison

Each weapon has two solo Guild hunts per target. The first two v0.9.0 attempts per target count for damage. [Previous Greatbow](Greatbow%20threat%20release.md) used the identical threat policy. [Bow, Heavy Bowgun and Hammer](Greatbow%20field%20strafe.md) use archived High Rank field trials with their own equipment and controllers. This comparison covers three reference weapons. It cannot establish a ranking of the entire roster.

| Net monster HP lost per quest minute | v0.9.0 | Previous Greatbow | Bow | Heavy Bowgun | Hammer |
|---|---:|---:|---:|---:|---:|
| Rathian | 45.22 | 20.79 | 15.45 | 5.70 | 19.00 |
| Rajang | 32.35 | 23.67 | 15.45 | 22.48 | 55.03 |
| Glavenus | 38.58 | 30.99 | 10.69 | 18.00 | 45.39 |
| Pooled | **38.84** | 24.82 | 13.82 | 15.54 | 40.41 |
| Median hunt rate | 32.73 | 23.91 | 13.08 | 11.93 | 37.52 |

The pooled rate divides total HP change by elapsed quest minutes, including travel and returns to camp. Gross damage rose from 32.26 to 60.27 HP/min. Rathian regained 780 of 1,395 HP lost, bringing that matchup from 102.56 gross to 45.22 net HP/min. The new hunter recorded 1,414 net HP in 2,184.218 seconds. These are whole-quest HP changes from small, variable samples. The difference in pooled rates cannot be attributed solely to the raw power increase.

## Strafe and survival

A 3.406-second recording gap in Rajang B obscured the recovery pose for shot four. Its verified quest HP and five launches remain in the first-attempt damage comparison. Rajang C replaces it only in the complete-pose analysis below. The replacement removed 1,470 HP versus 312 in B. Substituting it for damage would increase the six-hunt pooled rate to 76.16 HP/min. All seven new attempts ended on the third faint.

| Target | Hits / launches | Strafes moving at least 40 units | Median lateral travel | HP loss within 2 s of launch |
|---|---:|---:|---:|---:|
| Rathian | 8/18 | 18/18 | 360.2 | 1/18 |
| Rajang | 11/12 | 11/12 | 353.6 | 2/12 |
| Glavenus | 7/9 | 5/9 | 72.1 | 8/9 |
| Combined | 26/39 | 34/39 | 336.2 | 11/39 |

Median travel across requested strafes increased from 255.7 to 336.2 units. None moved at least 40 units in the wrong direction. The hunter lost HP after 28% of shots, compared with 47% previously. One Rajang interval had incomplete coverage after a confirmed 59 HP loss. The table counts that hit. The conventional complete-window count is 10/38. One emergency shot fired without a matching controller decision. No change was made to the release policy during the test.

The median ready time was 3.000 seconds. All 40 sampled pulls with multiple poses had zero hunter position drift and zero settled tip drift. One armor activation resisted a reaction and still cost 31 HP. Glavenus remains the hardest recovery matchup. Longer travel helps only if the hunter has time to use it.

## Build and verification

The local development profile is `--greatbow-balance final90` with the matching `GB_GUILD_TRIALS=1` Greatbow Feedback module. The public installer and default build are unchanged. Tests used isolated saves, a single game instance at a time and freely moving monsters. The pinned native image passed at two relocation addresses, including signed affinity, 24 matched power cases, repeated contacts, all six styles, emergency shots, Arts, the draw lock, armor, left/right movement, turned aim, stick release, interruptions and missing projectiles. The paired Windows feedback test passed.

The [audit data](Greatbow%20v0.9.0%20combat.json) records first-attempt damage under `first_attempts`, the complete-pose cohort under `v0.9.0`, and the supplemental Rajang capture under `excluded`. Reproduce from the Greatbow directory with the private captures and checked-in baselines.

```sh
python -B tools/audit_greatbow_final90.py <final90-folder> docs report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```

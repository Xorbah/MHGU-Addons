# Greatbow field comparison at 3.0 seconds

The Greatbow led this four-weapon test in pooled damage per minute. Its strongest matchup was Rathian. Hammer survived longer overall and led on Rajang. **Keep damage unchanged.** The next useful checks are the missed firing opportunities against Glavenus and the direction of movement when Rathian hits during recovery.

All 24 solo Guild hunts ended on the third faint. These are results from automated gamepad inputs in live High Rank quests. Two attempts per matchup and no clears leave substantial uncertainty about player performance. There was no separate strafe-off or longer-draw group in this test.

## Damage and survival

Each cell shows **net monster HP removed per quest minute** across two hunts. The pooled row uses the total net damage and elapsed time of all six hunts per weapon.

| Target | Greatbow | Bow | Heavy Bowgun | Hammer |
|---|---:|---:|---:|---:|
| Rathian | **74.16** | 15.45 | 5.70 | 19.00 |
| Rajang | 48.73 | 15.45 | 22.48 | **55.03** |
| Glavenus | **46.52** | 10.69 | 18.00 | 45.39 |
| All three | **57.41** | 13.82 | 15.54 | 40.41 |

| Weapon | Gross HP lost / min | HP restored, total | Net HP lost / min in same area | Hunter HP lost / min in same area | Mean time to third faint |
|---|---:|---:|---:|---:|---:|
| Greatbow | 74.10 | 591 | 108.54 | 171.25 | 5m 54s |
| Bow | 16.93 | 89 | 30.28 | 205.82 | 4m 47s |
| Heavy Bowgun | 25.59 | 295 | 33.37 | 210.31 | 4m 53s |
| Hammer | 49.59 | 415 | 68.28 | 134.21 | 7m 32s |

Gross damage sums recorded monster HP drops from all sources. Net damage subtracts recovery. All observed monster healing occurred on Rathian. Quest time includes preparation, pursuit, area changes and returns from camp. Same-area time counts intervals that begin with the hunter alive in the target's area. Hunter loss counts HP drops even when the hunter later heals.

On Rajang the Greatbow led Hammer during shared area time (123.56 vs 112.89 net HP/min), but spent only 319 of 809 seconds there, compared with Hammer's 412 of 846. On Glavenus the two weapons were within 1.13 net HP/min. Hammer removed 790 HP over the two attempts and Greatbow removed 421. The second Greatbow hunter spent 147 seconds in the same area without issuing a draw input. That zero-damage hunt is included.

## Draw and recovery

| Target | Plants | Hits / shots | Confirmed strafes | Lost HP within 2 s | Loss of 30+ in one sample |
|---|---:|---:|---:|---:|---:|
| Rathian | 13 | 10/11 | 10/11 | 2/11 | 1/11 |
| Rajang | 8 | 5/6 | 4/6 | 2/6 | 1/6 |
| Glavenus | 9 | 5/6 | 6/6 | 2/6 | 1/6 |
| Total | 30 | 20/23 | 20/23 | 6/23 | 3/23 |

The 24 observed ready transitions had a median of 3.000 seconds from the first plant sample. Median time to launch was 3.078 seconds. All 30 sampled pulls showed zero hunter root and tip drift. All 21 ordinary releases were in the precision window. The other two were Arts. Hits count releases with at least one target contact.

The controller requested a sidestep after each launch. A confirmation requires at least 40 game units in the requested direction along the lateral axis of the shot, measured during grounded firing recovery before a roll, reaction or free movement. Left registered 12/13 and right 8/10. Four of the 20 confirmed strafes still saw HP loss within two seconds. These observations cannot establish how many hits strafing prevented.

- Rajang A, shot 2 moved 15.5 units right before a hit reaction at 0.203 s.
- Rajang B, shot 3 entered a reaction at 0.062 s before any measurable movement. HP stayed level.
- Rathian B, shot 6 moved 75.6 units opposite the right input just before a reaction at 0.235 s. The trace cannot distinguish collision displacement from a steering error. The [direction retest](Greatbow%20strafe%20direction.md) found an outside contribution and a separate overlap in the automated stick commands.

## Controls and verification

The [same development build as Diablos](Greatbow%20strafe.md) used a 24-tick plant and 66-tick pull. The native weapon and feedback hashes matched the trial. All 24 native damage cases matched the previous 108-tick build at both relocation addresses. No damage, lock, strafe, or installer changes were made.

The isolated hunters used the prepared Guild loadouts, Greatbow level 3 and comparison weapons level 7, level 4 class-appropriate armor, an Ancient Potion at camp and a Cold Drink on Rajang. The trials used freely moving monsters, the existing monster-specific gamepad tactics and the same post-launch input rules across the Greatbow hunts. Preferred ammunition was selected on every sampled release. One Bow contact on Rathian could not be assigned to a release. The HP comparisons use the monster health trace independently of contact attribution.

The first Glavenus attempt stalled at the camp fence for 98 seconds and reached the monster at 206 seconds. It is recorded separately as a route pilot. The replacement and all seven other comparison runs used the same camp waypoint and reached Glavenus in 31–35 seconds. No combat result was dropped for low performance.

## Reproduction

The [audit data](Greatbow%20field%20strafe.json) includes the route pilot, all 24 scored runs, individual launches, loadouts, timing samples and pooled results. Use `field_recorder(folder, source)` with the frozen Diablos `strafe90.py` recorder. Run `greatbow_field90_route.py` from the isolated capture folder while collecting hunts. Create `stop-routing` there to stop it. With the private captures and validation files available, run the following from the Greatbow folder.

```sh
python -B tools/audit_greatbow_field90.py <field-strafe90> <diablos-strafe90> <diablos-draw108>/draw108/validation.json report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```

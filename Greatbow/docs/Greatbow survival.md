# High Rank Greatbow defense retest

**Use the revised test hunter against Rajang and Rathian. Keep the previous one against Diablos.** All 18 full attempts ended in three faints. The test shows where the hunter made better decisions, with no successful clear to establish competitive performance.

## Results

Each row pools three independent solo Guild hunts. Combat time is the median time alive in the monster's area. The HP loss rate uses all combat seconds in that row and includes lethal hits. Net damage per minute uses the entire quest, including camp and travel, and subtracts monster healing.

| Target | Controller | Combat time | Hunter HP lost/min in combat | Perfect / accepted Braces | Heals / requests | Clean rolls / observed | Hits / shots | Net damage/min |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rajang | Previous | 150.4 s | 214.4 | 0/4 | 13/19 | 8/9 | 1/2 | 3.7 |
| Rajang | Revised | 191.8 s | 182.0 | 5/6 | 12/16 | 12/13 | 3/7 | 17.1 |
| Rathian | Previous | 219.7 s | 160.9 | 5/7 | 17/21 | 19/24 | 5/6 | 3.6 |
| Rathian | Revised | 215.2 s | 150.2 | 4/9 | 17/22 | 25/33 | 6/7 | 9.5 |
| Diablos | Previous | 190.2 s | 183.1 | 5/6 | 15/18 | 16/24 | 6/11 | 20.5 |
| Diablos | Revised | 178.4 s | 177.6 | 1/4 | 14/16 | 16/25 | 2/6 | 3.9 |
| All | Previous | 190.2 s | 183.0 | 10/17 | 45/58 | 43/57 | 12/19 | 9.4 |
| All | Revised | 191.8 s | 167.3 | 10/19 | 43/54 | 53/71 | 11/20 | 10.0 |

## What changed

* **Rajang** benefited most from estimating the rush impact from the starting distance. Five of six accepted Braces were perfect, with one additional reaction blocked. Time below 35 HP fell from 28.0% to 14.5% of combat. The hunter hit three times on seven releases. Two of those hits came in the last run.
* **Rathian** took more net damage and the hunter lost 6.7% less HP per combat minute. Perfect Brace conversion fell from 5/7 to 4/9. The revised controller is a provisional choice for this matchup because of the lower incoming damage and higher output. Monster healing erased 562 of 762 gross damage in the revised runs.
* **Diablos** exposed the cost of defending too often. The revised hunter started nine draws versus 15, released six shots versus 11 and lost four hits. The small reduction in incoming HP loss did not justify the drop in offense. The next experiment should keep the earlier planting decisions and test charge timing separately.
* **Across all three**, healing confirmations rose from 77.6% to 79.6% of requests, while total confirmed requests fell from 45 to 43. Perfect Brace totals were tied at ten. The fraction of rolls without an immediate HP loss went from 75.4% to 74.6%. These small samples do not establish an overall improvement in dodging or Brace timing. The matchup choices were made after seeing these results and need independent confirmation.

## Controller and measurements

The [defense controller](../tools/greatbow_survival.py) estimates contact from observed motion and starting distance. When mobile, it steps across the attack line and tries one timed roll if stamina allows. During a plant it only requests Brace, aiming for the existing 15-frame window. The previous aiming, shot-selection and release policies remain in use. Perfect Brace resists a reaction and can refund stamina. It does not erase damage.

The hunter prioritizes a potion below 100 HP before the first faint and below 66 afterward. It separates sheathing from drinking, retreats during a threat and clears pending requests on interruption or faint. A confirmed request requires an item-use action and an observed gain of at least 20 HP associated with the request. The broader item-use counter in the JSON also counts recovery outside these requests. Clean rolls are observed roll starts with no HP loss through the next 0.75 seconds, including the transition into the roll. This cannot establish whether the monster would have hit. Brace counts come from native counters, excluding failed button inputs. One Perfect Brace can block a second reaction.

All runs used disposable saves, free-moving targets, camp preparation, level 4 Rathalos S gunner armor, level 3 Petrified Greatbow, 99 attack, 80% affinity, 50 Power Coatings Lv1 and the same Guild Arts. The same precision build ran throughout. The 24-tick plant and 120-tick pull still total 4.8 seconds at normal speed. The planted movement lock, limited pivot, 180/185 standard and precision motion values and disabled passive Draw Guard were unchanged.

Five extra starts timed out in camp before preparation finished, four previous and one revised. All were replaced. The number of concurrent solo clients was reduced from four to three during the batch. Monster HP rolls, travel, frame pacing and attack patterns varied. These are independent attempts without matched seeds. The [audit data](Greatbow%20survival.json) includes each attempt, the five exclusions and the build and recorder hashes.

## Recheck

The [recorder selector](../tools/greatbow_guild_recorder.py) chooses the measured default for each quest. Explicit Base and Defense comparison arms override it. The two frozen input loops, isolated game files and raw captures stay in the private test workspace. With those captures available, run the following from the Greatbow directory.

```sh
python -B tools/audit_greatbow_survival.py <capture-folder> <output.json>
python -B -m unittest discover -s tests -p 'test_*.py'
```

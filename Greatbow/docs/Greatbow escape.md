# Greatbow post-shot defense against High Rank Diablos

**Keep the previous firing policy for comparison.** The new escape triggered only once in six live hunts. The hunter took 73 damage before the roll began. Fewer shots coincided with dangerous charges in this set, so the lower average damage after firing does not establish that the escape worked.

| Six solo Guild hunts per controller | Previous (Tempo) | Sideways escape |
| --- | ---: | ---: |
| Plants / shots / hits on Diablos | 31 / 26 / 23 | 26 / 23 / 14 |
| Hit rate | 88.5% | 60.9% |
| Shots per quest minute | 0.684 | 0.541 |
| Shots per minute in the same area | 1.70 | 1.29 |
| Direct damage per quest minute | 40.6 | 24.8 |
| Direct damage per minute in the same area | 100.9 | 59.3 |
| Hunter HP lost per minute in the same area | 176.2 | 176.7 |
| Mean HP lost in the two seconds after firing | 25.54 | 8.41 |
| Post-shot windows with any HP loss | 13 / 26 | 7 / 22 |
| Post-shot windows with a hit of at least 30 HP | 10 / 26 | 4 / 22 |
| Interrupted plants | 5 | 3 |
| Clears | 0 / 6 | 0 / 6 |

All twelve hunts ended on the third faint. The six new hunts lasted 42.5 minutes combined. Hunt A's first shot lacked a complete two-second observation and is excluded only from the post-shot outcomes. No hunts were excluded. The monster moved freely, with different attack sequences and starting HP across hunts.

## What happened on the charge

The test hunter checks the direction of the head and recent movement at release. For an incoming rush at 650 to 2,250 game units with at least 150 stamina, it saves the backward Recoil Step, steers to the side away from the head and requests a normal roll after the first 18 recovery ticks. The escape direction stays fixed relative to the ground as the camera turns. A second attempt is allowed only if the hunter is ready and no roll was observed.

In hunt C, shot 2, the hunter released from 1,288 units. The stick moved sideways at 0.50 seconds. The game showed movement at 0.656 seconds, when the controller requested the roll at tick 19. Diablos hit at 0.719 seconds. No roll appeared in the action history. The other 22 shots used the previous behavior. Three arrows missed while Diablos was burrowing.

The previous group had 13 complete post-shot windows starting during a rush, including eight with heavy damage. The new group had seven such windows and one heavy hit. Across the remaining windows the hunter lost 110 HP previously and 112 HP in the new group. The single escape attempt cannot account for the overall drop in post-shot damage or establish the cause of the lower firing rate.

## Replay and next test

Replaying the decision on the previous recordings flagged seven of eight heavy rush hits, including six of the seven that cost 73 or 74 HP. Two of the flagged hits landed within 0.60 seconds. The replay uses only observations already available at the decision, with the most recent same-draw pose up to 0.25 seconds old. It cannot establish what would have happened after a different input.

The next test should compare earlier lateral stick input against the current timing on repeated head-on charges. Keep the roll outside the Recoil Step window. Record actual lateral displacement before contact and confirmed rolls, and track firing frequency separately. The existing escape remains opt-in.

## Controls and reproducibility

Both groups used isolated hunters in quest 1002 with the same Guild loadout, Power Coating, game build and damage rules. The 4.8-second draw and planted movement lock were unchanged. All 26 new sampled pulls had zero hunter root drift and zero tip drift after tick zero. Peak tip drift including tick zero was 0.1192 game units.

All 22 ordinary shots in the new trial were precision releases at motion value 195. The remaining shot was Siegebreaker III in hunt C. Its five verified contacts dealt 17, 31, 24, 31 and 31 HP, counted as one arrow and one successful release. The audit checks the shell log, Hunter Art counters, contact motion values and individual HP changes. It attributed 1,056 of 1,060 net HP to direct hits.

The [shot records](Greatbow%20escape.json) include inputs, release timing, observed actions, damage and replay decisions. Use `guild_recorder(folder, 1002, arm="Escape")` with the pinned Power build and part observer for this optional test. Reproduce the comparison from the two capture folders with the following commands.

```sh
python -B tools/audit_greatbow_escape.py <diablos-tempo> <diablos-escape> report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```

# Greatbow after camp preparation

**All 30 hunts ended in three faints.** There are no successful clear times. In this scripted comparison, Aerial sustained the highest rate of net HP loss, while Hammer removed the most total HP and lasted longest. The two Rajang runs alone ranged from 21 to 678 net HP for Aerial. Treat the results as a test of controller execution. They do not support a damage adjustment or establish a weapon ranking.

[Per-hunt data](Greatbow%20prepared%20hunts.json) | [Test hunter](../tools/greatbow_prepared.py) | [Validation](../tools/audit_greatbow_prepared.py)

## Results across three monsters

Six hunts per row. Aerial and Alchemy use Greatbow. Other weapons use Guild. Damage rates include time spent in camp, traveling and recovering from faints. The opening column measures net HP removed in the first 90 seconds after reaching the target area. Drinks are confirmed recoveries across six attempts. Times are minutes and seconds.

| Hunter | Clears | Gross HP | Net HP | Gross HP/min | Net HP/min | First 90 s mean net HP | Median third faint | Drinks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Aerial | 0 | 2804 | 2609 | 70.5 | 65.6 | 140.5 | 6:30 | 9 |
| Alchemy | 0 | 1430 | 874 | 35.7 | 21.8 | 51.7 | 6:28 | 17 |
| Bow | 0 | 282 | 282 | 7.7 | 7.7 | 20.7 | 5:52 | 17 |
| Heavy Bowgun | 0 | 772 | 599 | 21.7 | 16.8 | 69.7 | 5:44 | 15 |
| Hammer | 0 | 3214 | 2693 | 67.0 | 56.1 | 235.2 | 7:23 | 27 |

### Net monster HP removed in each repeat

Each cell lists run A / run B on the same quest. Higher numbers mean more HP removed.

| Hunter | Diablos | Rathian | Rajang |
|---|---:|---:|---:|
| Aerial | 545 / 415 | 409 / 541 | 678 / 21 |
| Alchemy | 44 / 94 | 105 / 482 | 4 / 145 |
| Bow | 28 / 25 | 42 / 39 | 45 / 103 |
| Heavy Bowgun | 66 / 187 | 22 / 139 | 71 / 114 |
| Hammer | 1301 / 644 | 0 / 238 | 78 / 432 |

Aerial landed 12 of 14 standard releases against Diablos, including five powered follow-ups. Alchemy landed three of six releases. Across all three monsters, Aerial converted 11 of 26 vaults into powered contacts, including 11 of 12 completed follow-up releases. The largest loss of opportunities occurred before releasing the arrow. Alchemy converted two of 11 loads into support activations.

**Recommendation.** Keep the weapon's damage and draw timing fixed. Review the vaults that ended before a replant and the loaded shots that failed to activate support. Establish a clear with a player-controlled High Rank reference run on the same gear before using these test hunters to make balance decisions.

## What happened in combat

### Aerial Greatbow

The controller now aims with the stick during landing and retries the draw while the rebound window is open. It can also vault from a close evade. The table includes both routes. Each counted chain requires observed contact-vault action 236, landing action 266 and a new plant before release. A powered contact requires a new contact counter with motion value 200 within one second of the release. A previous hit's motion value can persist through a miss, so it cannot establish another hit by itself.

| Target | Vaults | Landings | Replants | Releases | Powered contacts |
|---|---:|---:|---:|---:|---:|
| Diablos | 10 | 9 | 7 | 6 | 5 |
| Rathian | 8 | 6 | 4 | 3 | 3 |
| Rajang | 8 | 7 | 5 | 3 | 3 |
| Total | 26 | 22 | 16 | 12 | 11 |

The first Diablos run offers a useful example. The hunter vaulted at 95.17 s, landed at 96.91 s, planted at 97.88 s and fired at 100.05 s. The contact at 100.24 s coincided with a 52 HP drop. The native aerial melee counter recorded 0 jump contacts. Vaulting and the powered arrow are separate from landing that melee hit.

### Alchemy Greatbow

The controller holds a full draw long enough to brew a dose, loads it during the next draw and resets its count after a faint. It recorded **14 brews, 11 loads, 2 support activations and 2 refunds**. Loading alone does not guarantee an activation. Solo results cannot measure benefits to teammates.

### Targeting, Arts and the planted lock

The hunter sidesteps Diablos while it is underground or rushing, waits for a stationary recovery, then aims from the new bearing. Across four Greatbow hunts against Diablos the controller issued 11 recovery inputs. Replants, Arts, equipment and different encounter rolls also affect the results. This comparison cannot isolate the contribution of the targeting change.

The Greatbows started 5 Hunter Arts and released 2. The comparison controllers had Absolute Readiness and Absolute Evasion equipped. Full-to-empty meter transitions while alive in combat totaled 0 for Bow, 1 for Heavy Bowgun and 10 for Hammer. The Art types, slot counts and frequency of use differed.

Across 84 starts, the Greatbows recorded 56 releases, 26 reaction interruptions and 2 unresolved draws. The 56 recorded release poses showed at most 0 cm of boot drift and 0.00101 cm of tip drift. The standard 0.8 s plant, 4.0 s draw, existing style modifiers, planted pivot and damage were unchanged.

### Ammunition

| Hunter | Hit releases | Standard releases | Preferred samples | All slot samples |
|---|---:|---:|---:|---:|
| Aerial | 26 | 30 | 31 | 31 |
| Alchemy | 13 | 26 | 26 | 26 |
| Bow | 16 | 29 | 29 | 29 |
| Heavy Bowgun | 42 | 70 | 70 | 70 |

A hit release has at least one logged target contact. Contacts are grouped by release order and can overlap in flight. Slot observations come from independent native counters and can differ from the number of actions. Greatbow carried 50 Power Coatings Lv1, Bow carried 50 Power Coatings Lv2 and Heavy Bowgun carried 99 Normal Lv2 rounds.

## Conditions and scoring

- Two independent live, scripted solo attempts per hunter and monster in High Rank Village quests 807, 1002 and 1006. The second pass reversed the quest and hunter order. No held targets, game pauses or combat stat writes. The hunters used live action and location readings to send controller inputs. These runs measure the test controllers, with limited weapon rotations and no human play.
- The direct launcher skips the canteen. Each isolated hunter used an Ancient Potion in camp and reached 150 HP and 900 internal stamina units. All entered the target's area at 150 HP. No food skills were applied. Desert hunters also selected a Cold Drink. After a faint the hunter returned with normal unbuffed stats. Each carried ten Mega Potions. A confirmed drink requires the item animation and at least 20 HP recovered after engagement.
- Level 4 Rathalos S armor in the corresponding gunner or melee version. First-line Greatbow Lv3, Bow Lv7, Heavy Bowgun Lv7 and Hammer Lv7. No charms, decorations or Palicos. All Arts started empty. Aerial equipped Siegebreaker III. Alchemy added Dragonstake III and Heavenfall III. Guild was used for each comparison class.
- Gross HP adds recorded monster health decreases from all sources. Net HP subtracts recovery. For example, Rathian recovered all 442 HP lost in Hammer's first run. Rates pool each hunter's six runs and include camp preparation, travel, healing and faint recovery. Prior [High Rank runs](Greatbow%20high%20rank%20field.md) began in the target area, so their whole-quest rates use a different start point.
- The opening window begins on first entry into the target's area, whether or not the hunter is in range. The timer continues during any subsequent travel or faints. Times use the recorder clock with up to five clients running. The largest interval between recorded samples was 0.969 seconds.
- Four short setup checks and two controller pilots were recorded separately. Both full pilots ended in three faints. All 30 scheduled comparisons are included. The [audit script](../tools/audit_greatbow_prepared.py) verifies the schedule, equipment, preparation, combat build and outcomes against the private captures. The shared results contain no hunter saves.

## Individual attempts

| Target | Hunter | Run | Start HP | Gross HP | Regained | Net HP | First 90 s net HP | Third faint | Drinks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Diablos | Aerial | A | 5580 | 545 | 0 | 545 | 239 | 6:03 | 0 |
| Diablos | Aerial | B | 5580 | 415 | 0 | 415 | 42 | 7:32 | 2 |
| Diablos | Alchemy | A | 5445 | 44 | 0 | 44 | 36 | 7:07 | 2 |
| Diablos | Alchemy | B | 5580 | 94 | 0 | 94 | 60 | 6:55 | 3 |
| Diablos | Bow | A | 5310 | 28 | 0 | 28 | 28 | 5:25 | 3 |
| Diablos | Bow | B | 5445 | 25 | 0 | 25 | 0 | 6:57 | 0 |
| Diablos | Heavy Bowgun | A | 5580 | 66 | 0 | 66 | 66 | 5:22 | 0 |
| Diablos | Heavy Bowgun | B | 5445 | 187 | 0 | 187 | 153 | 6:34 | 2 |
| Diablos | Hammer | A | 5310 | 1301 | 0 | 1301 | 527 | 9:44 | 5 |
| Diablos | Hammer | B | 5580 | 644 | 0 | 644 | 211 | 6:11 | 2 |
| Rathian | Aerial | A | 4500 | 409 | 0 | 409 | 2 | 6:56 | 2 |
| Rathian | Aerial | B | 4365 | 736 | 195 | 541 | 309 | 5:31 | 3 |
| Rathian | Alchemy | A | 4365 | 460 | 355 | 105 | 0 | 6:02 | 4 |
| Rathian | Alchemy | B | 4500 | 683 | 201 | 482 | 214 | 5:54 | 2 |
| Rathian | Bow | A | 4500 | 42 | 0 | 42 | 0 | 6:07 | 6 |
| Rathian | Bow | B | 4500 | 39 | 0 | 39 | 0 | 5:31 | 2 |
| Rathian | Heavy Bowgun | A | 4365 | 195 | 173 | 22 | 33 | 5:43 | 3 |
| Rathian | Heavy Bowgun | B | 4500 | 139 | 0 | 139 | 0 | 5:45 | 4 |
| Rathian | Hammer | A | 4365 | 442 | 442 | 0 | 356 | 6:05 | 2 |
| Rathian | Hammer | B | 4230 | 317 | 79 | 238 | 100 | 5:18 | 3 |
| Rajang | Aerial | A | 5445 | 678 | 0 | 678 | 251 | 5:23 | 0 |
| Rajang | Aerial | B | 5310 | 21 | 0 | 21 | 0 | 8:19 | 2 |
| Rajang | Alchemy | A | 5580 | 4 | 0 | 4 | 0 | 8:28 | 4 |
| Rajang | Alchemy | B | 5445 | 145 | 0 | 145 | 0 | 5:37 | 2 |
| Rajang | Bow | A | 5445 | 45 | 0 | 45 | 45 | 5:37 | 6 |
| Rajang | Bow | B | 5445 | 103 | 0 | 103 | 51 | 7:02 | 0 |
| Rajang | Heavy Bowgun | A | 5310 | 71 | 0 | 71 | 52 | 6:50 | 3 |
| Rajang | Heavy Bowgun | B | 5445 | 114 | 0 | 114 | 114 | 5:21 | 3 |
| Rajang | Hammer | A | 5580 | 78 | 0 | 78 | 1 | 8:35 | 5 |
| Rajang | Hammer | B | 5580 | 432 | 0 | 432 | 216 | 12:05 | 10 |

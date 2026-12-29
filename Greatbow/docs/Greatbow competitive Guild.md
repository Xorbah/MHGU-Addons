# Guild Greatbow balance against Great Maccao

**Keep the revised damage values in testing.** In 15 fresh, automated Low Rank hunts, the revised Greatbow removed 60.1 monster HP per minute. That was 20% above the original Greatbow and ahead of Bow. It trailed Heavy Bowgun by 14% and Great Sword by 21%. Restricting both Greatbow groups to the 860 HP monster reduced the observed increase to 13%. The original group then had only two qualifying hunts.

The revised Greatbow cleared once in 12m 41s. The final attempt ended in a third faint with 2 HP left on the monster. Each weapon had at most one clear, so individual victory times tell us little about typical completion times. These trials used one monster and one style. The [earlier exploratory runs](Greatbow%20Guild%20defense.md) are separate.

## What to test next

* **Check precision timing under player control.** All 46 revised releases were sampled. None used the 185 precision value. Standard shots accounted for 34 releases, and the other 12 were overdrawn or exhausted. This trial cannot establish the benefit of the precision increase.
* **Check the test hunter's low-health behavior.** The [attack controller](../tools/greatbow_punish.py) requires at least 35 HP to start a normal draw. The revised hunter spent 672 seconds below that threshold while alive in the same area as the monster (39% of that time). The original spent 744 seconds there (41%). Healing, incoming attacks and evasion also occupy these intervals. They are not all safe shooting opportunities.
* **Repeat at High Rank before changing the default.** Keep the 24-tick plant, 120-tick pull, planted pivot and movement lock. Keep Draw Guard separate. Just half of the revised shots connected, close to the original 51%. Record misses and interruptions on a second monster before considering another damage increase.

## Full hunts

| Weapon | Clears | Clear times | Net HP/min | Same-area HP/min | Faints | Hunter HP lost/min |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Great Sword | 1/3 | 11:39 | 76.5 | 118.2 | 8 | 38.3 |
| Heavy Bowgun | 1/3 | 8:51 | 69.9 | 119.8 | 8 | 45.3 |
| Revised Greatbow | 1/3 | 12:41 | 60.1 | 83.2 | 8 | 29.4 |
| Original Greatbow | 0/3 | — | 50.1 | 67.1 | 9 | 32.0 |
| Bow | 0/3 | — | 42.8 | 65.2 | 9 | 49.9 |

Net HP/min divides the total monster HP removed by the total wall time of all attempts, including pursuits and carts. The same-area rate uses only intervals starting with the hunter alive in the same non-camp area as Great Maccao. Healing and repositioning within that area still count. Hunter HP lost/min is gross HP loss over the full hunt. Clear times appear only for confirmed victories.

## Starting HP comparison

Each comparison uses only starting HP rolls shared by both groups. The rate for each shared roll pools damage and time across its eligible hunts. The displayed rate weights each shared roll equally. A single run on either side warrants particular caution.

| Other weapon | Shared HP | Revised hunts | Other hunts | Revised HP/min | Other HP/min |
| --- | --- | ---: | ---: | ---: | ---: |
| Original Greatbow | 860 | 3 | 2 | 60.1 | 53.2 |
| Bow | 860 | 3 | 3 | 60.1 | 42.8 |
| Heavy Bowgun | 860 | 3 | 1 | 60.1 | 68.7 |
| Great Sword | 860 | 3 | 1 | 60.1 | 69.1 |

## Individual outcomes

| Weapon | Run | Initial → final HP | Duration | Faints | Net HP/min |
| --- | --- | ---: | ---: | ---: | ---: |
| Revised Greatbow | D | 860 → 238 | 11:52 | 3 | 52.4 |
| Revised Greatbow | B | 860 → 0 | 12:41 | 2 | 67.8 |
| Revised Greatbow | E | 860 → 2 | 14:23 | 3 | 59.6 |
| Original Greatbow | A | 860 → 40 | 13:44 | 3 | 59.7 |
| Original Greatbow | B | 920 → 255 | 14:43 | 3 | 45.2 |
| Original Greatbow | C | 860 → 390 | 10:32 | 3 | 44.6 |
| Bow | A | 860 → 520 | 7:54 | 3 | 43.0 |
| Bow | B | 860 → 759 | 6:47 | 3 | 14.9 |
| Bow | C | 860 → 346 | 7:36 | 3 | 67.6 |
| Heavy Bowgun | A | 920 → 537 | 7:58 | 3 | 48.1 |
| Heavy Bowgun | D | 860 → 439 | 6:08 | 3 | 68.7 |
| Heavy Bowgun | C | 800 → 0 | 8:51 | 2 | 90.4 |
| Great Sword | A | 920 → 0 | 11:39 | 2 | 79.0 |
| Great Sword | B | 920 → 183 | 9:16 | 3 | 79.5 |
| Great Sword | C | 860 → 324 | 7:45 | 3 | 69.1 |

## Greatbow shot behavior

| Profile | Draws | Interrupted | Fired | Target contacts | Standard | Precision | Overdraw | Exhausted | Unsampled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Revised Greatbow | 71 | 25 | 46 | 23 | 34 | 0 | 9 | 3 | 0 |
| Original Greatbow | 65 | 22 | 43 | 22 | 30 | 0 | 7 | 5 | 1 |

A release is counted at the native firing action. The motion values come from the current shot during recovery. If recovery was missed, no stale contact value is substituted. Projectile contacts use the quest monster's actor ID. Contact and motion counts do not identify how much HP each individual shot removed.

## Conversion and planted position

| Greatbow | Draws reaching release | Releases hitting target | Draws hitting target | Range of per-hunt median draws | Max boot drift | Max tip drift |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Revised Greatbow | 64.8% | 23/46 (50.0%) | 32.4% | 4.80 to 4.86 s | 0 cm | 0.00050 cm |
| Original Greatbow | 66.2% | 22/43 (51.2%) | 33.8% | 4.81 to 4.83 s | 0 cm | 0.00098 cm |

A shot with at least one matched contact counts as one hit, even if it hits more than once. Boot and tip measurements cover recorded planted poses. Sampling gaps mean they cannot rule out every transient change.

## Controls and limitations

All 15 complete runs used the same recorder and controller versions on Village quest 206, starting in area 5. Each run used a separate save with 100 initial HP, ten Mega Potions, Guild style, no Hunter Arts and level 3 Rathalos armor appropriate to the class. Rathalos equipment comes later in Low Rank than this quest. The game ran on the same PC with up to four audit clients at a time. Concurrent load varied. These are scripted solo hunts, and the results depend on the controller for each weapon.

Both Greatbows used level 2 Petrified Greatbow with 76 attack and 80% affinity. The revised build used 180 standard and 185 precision motion values. The original used 165 and 175. Both retained 190 overdraw, slow draw, planted movement lock, stock recovery, normal projectile speed and existing Brace. Draw Guard was disabled. The other three weapons used the control image and level 4 first-line weapons. Bow and Heavy Bowgun had 120 attack. Great Sword had 110. Both bows began with 50 Power Coatings Lv1. Heavy Bowgun began with 99 Normal Lv2 rounds. Ammunition checks cover sampled launches until depletion.

The first lost pursuit exposed a navigation problem. I applied a 90-second rule to every recording, including completed hunts. A hunter who remained within 50 cm of one position for that long while alive and in another area from the monster triggered a replacement. All such recordings were retained outside the comparison. The table lists each excluded run.

| Excluded recording | Longest stalled pursuit | HP at cutoff |
| --- | ---: | ---: |
| great_26_2_NewPrecisionAuditA0-206-1 | 298.4 s | 439 |
| great_26_2_NewPrecisionAuditC0-206-1 | 155.6 s | 344 |
| hbg_11_4_NewControlAuditB0-206-1 | 134.0 s | 314 |

## Verification

The audit checks the native image hash recorded by the launcher, live equipment, initial conditions, ammunition, controller digests and the quest outcome. A clear requires a target death action and a quest photo request. Failures require three confirmed faints. The raw recordings and test saves stay in the local lab. Run `python -B tools/audit_greatbow_competitive.py "$trial" "$output"` against that folder to recreate the [anonymized results](Greatbow%20competitive%20Guild.json).

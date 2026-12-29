# Greatbow landing and support retest

**The revised test hunter replanted more often and used fewer Alchemy doses on misses.** It landed the same number of powered Aerial shots. All 12 new scripted hunts ended in three faints. There is no successful player-controlled reference or competitive clear-time result yet. Keep damage, the planted lock and the slow draw unchanged.

[Individual results](Greatbow%20follow-up%20hunts.json) | [Previous matched hunts](Greatbow%20prepared%20hunts.md) | [Controller](../tools/greatbow_followup.py) | [Audit](../tools/audit_greatbow_followup.py)

## What changed

### Aerial

The hunter steers through touchdown, then buffers the draw in the final part of landing recovery. A nearby target can now be closer than 110 cm. A new dodge or sheathe waits until the opportunity has passed. The game still decides whether a vault, replant or hit succeeds.

| Six hunts per controller | Previous | Revised |
|---|---:|---:|
| Contact vaults | 26 | 28 |
| Recorded landings | 22 | 24 |
| Replants within 2.5 s of landing | 16 (73%) | 20 (83%) |
| Replants within 1.5 s | 15 | 19 |
| Releases following a replant | 12 | 14 |
| Fast releases after a timely plant | 11 | 14 |
| Powered contacts with a nearby target HP drop | 11 | 11 |

One late plant in each batch fell outside the 1.5 s check. The previous batch included an ordinary 4.8 s shot after a late plant. The stricter count requires a plant within 1.5 s and release in under 3 s. Timings use sampled elapsed time. Powered hits require a new contact with motion value 200, followed by a recorded HP decrease within 0.15 s.

Of the 20 new replants, five ended with a hit reaction and one with a faint before release. Three of the 14 released follow-ups lacked a confirmed powered contact. This is where the extra opportunities were lost. Against Diablos, one successful replant followed an input at just 87 cm. The contact at 128.14 s coincided with an 83 HP drop.

### Alchemy

The controller waits until draw ticks 97 through 115 and checks bearing, range, height and stamina before pressing A. It saves the dose when the target moves behind the hunter, out of reach or underground. It also tracks interrupted loads separately from arrows actually fired. The hunter takes additional opportunities against stationary targets.

| Six hunts per controller | Previous | Revised |
|---|---:|---:|
| Doses brewed | 14 | 12 |
| Doses loaded | 11 | 5 |
| Loaded arrows released | 8 | 5 |
| Support activations | 2 | 4 |
| Activations per load | 18% | 80% |
| Median time from load to release | 3.45 s | 0.66 s |

All four new activations were against Rathian, two in each run. The one loaded shot against Diablos missed. No Rajang shot met the loading conditions. The sample supports better selection against Rathian. It leaves open how useful the approach is against the other two targets or with teammates.

As a separate diagnostic, the late check was replayed against the 11 original load histories. It would have allowed three, including both original successes. This replay holds movement fixed and assumes the dose remains available. It cannot predict what would happen later in the hunt.

## Performance

Each row covers six attempts. Rates use the total elapsed time from camp and include travel, healing and cart recovery. Gross HP adds all recorded target HP decreases. Net HP subtracts recovery. Damage can include incidental sources, melee and Arts. The opening column is mean net HP removed in the first 90 seconds after entering the target's area.

| Controller | Gross HP/min | Net HP/min | Opening HP | Hit releases | Median third faint |
|---|---:|---:|---:|---:|---:|
| Previous Aerial | 70.5 | 65.6 | 140.5 | 26/30 | 6:30 |
| Revised Aerial | 72.2 | 65.9 | 184.3 | 30/37 | 6:48 |
| Previous Alchemy | 35.7 | 21.8 | 51.7 | 13/26 | 6:28 |
| Revised Alchemy | 33.4 | 26.9 | 8.3 | 11/26 | 7:21 |

Alchemy's net rate rose while its gross rate and opening damage fell. The target recovered 277 HP in the revised runs and 556 HP previously. The first new Rathian run alone accounted for 951 of Alchemy's 1,143 net HP. In the other Rathian run the monster recovered all 195 HP lost. These results are too variable to support a weapon balance change.

### Net HP removed in each repeat

The two values are attempts A and B. The last two columns aggregate the revised runs. A hit release has at least one target contact associated by release order, which can be ambiguous when projectiles overlap.

| Style | Target | Previous A / B | Revised A / B | Hit releases | Releases |
|---|---|---:|---:|---:|---:|
| Aerial | Rathian | 409 / 541 | 520 / 292 | 11 | 16 |
| Aerial | Diablos | 545 / 415 | 901 / 571 | 15 | 16 |
| Aerial | Rajang | 678 / 21 | 386 / 117 | 4 | 5 |
| Alchemy | Rathian | 105 / 482 | 951 / 0 | 8 | 16 |
| Alchemy | Diablos | 44 / 94 | 139 / 34 | 3 | 7 |
| Alchemy | Rajang | 4 / 145 | 12 / 7 | 0 | 3 |

## Test conditions and validation

- High Rank Village 807 Rathian, 1002 Diablos and 1006 Rajang, two full solo quests per style and target. The benchmark reuses the corresponding 12 earlier Greatbow runs. Gear and quest matched, with independent monster rolls. The other weapons were measured in the [previous comparison](Greatbow%20prepared%20hunts.md).
- Level 3 Greatbow, 99 displayed attack and 80% affinity, level 4 Rathalos S gunner armor, no charms or Palicos. Each hunter used an Ancient Potion in camp and reached 150 HP with full stamina. Desert hunters also used a Cold Drink. Each entered the target's area at 150 HP. All 63 ammunition samples showed Power Coating Lv1. Art meters began empty.
- The test hunter reads live movement and sends gamepad inputs. No combat module changes. The standard 0.8 s plant and 4 s draw, pivot and native style modifiers are unchanged. Among 63 recorded release poses, maximum boot drift was 0 cm and maximum tip drift was 0.00109 cm. The largest interval between observation samples was 1.875 s. Individual short actions may be missed.
- One Rajang setup timed out before engagement. The recorder could not confirm the Cold Drink. That camp-only attempt is in the exclusions and a fresh isolated save completed the same condition. No combat attempt was removed.
- Reproduce the export with the two private capture directories using `python tools/audit_greatbow_followup.py <revised> --old-captures <previous> --output results.json`. The shared JSON contains no game assets or saves.

## Player reference

A separate local launcher and passive observer are ready for a player-controlled Rathian hunt. A startup check reached camp with zero gamepad commands from the observer. The check ended before engagement and is excluded. Only a completed player attempt with a matching start can provide a reference. A successful clear requires both native target death and the quest photo signal.

The next useful comparison is a player-controlled Rathian clear with the same loadout. For the test hunter, review the six interrupted replants and the lack of viable support openings against Rajang before changing gameplay.

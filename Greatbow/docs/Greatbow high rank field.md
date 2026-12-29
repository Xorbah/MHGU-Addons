# Greatbow in High Rank hunts

**None of the 78 scripted hunts cleared.** Every hunter fainted three times. Greatbow removed 27.1 net monster HP per minute across six styles, close to the other 16 classes at 27.5. Its median time to the third faint was 4:30, compared with 5:25 for the others. These runs measure how the test hunters handled pressure. They cannot establish competitive clear times or justify changing Greatbow damage.

[Per-hunt results and exclusions](Greatbow%20high%20rank%20field.json) | [Low Rank comparison](Greatbow%20full%20roster.md) | [Test hunter](../tools/greatbow_high_rank.py) | [Capture checks](../tools/audit_greatbow_high_rank.py)

## Results by monster

Each row pools six Greatbow runs and 16 comparison runs. Hits count standard releases with at least one recorded contact on the target. The rate includes all changes to monster HP, including recovery, incidental damage, melee attacks and Hunter Arts. It divides total starting HP minus ending HP by total elapsed minutes, including pursuit, healing and cart recovery.

| Village quest | Greatbow net HP/min | Other classes net HP/min | Greatbow hits / releases | Greatbow plants | Median third faint, Greatbow | Median third faint, others |
|---|---:|---:|---:|---:|---:|---:|
| 807 Rathian | 65.2 | 23.6 | 15/23 | 33 | 4:11 | 5:00 |
| 1002 Diablos | 1.6 | 41.2 | 1/6 | 16 | 4:42 | 5:35 |
| 1006 Rajang | 21.7 | 17.6 | 5/12 | 19 | 4:29 | 5:42 |

Rathian accounted for 1,570 of Greatbow's 2,219 net HP removed. Against Diablos, three styles never released a standard arrow and only one of the six releases made contact. Reviewing failed plants and targeting after charges and burrows is more useful here than increasing the damage of every hit.

## What the revised controls changed

Guild, Striker and Adept each ran once per quest with the previous controller and once with the revised controller. These nine revised hunts are a subset of the 18 Greatbow hunts. The quest and equipment matched, with independent monster rolls. The changes included late stick correction for consistent lateral movement, safer approaches and healing decisions, follow-up inputs and equipped Hunter Arts. The comparison measures the combined change.

| Controller | Hunts | Net HP removed | Net HP/min | Hits / releases | Confirmed drinks | Median third faint |
|---|---:|---:|---:|---:|---:|---:|
| Previous | 9 | 490 | 13.0 | 6/13 | 0 | 4:09 |
| Revised | 9 | 1,373 | 32.5 | 13/22 | 25 | 4:49 |

The revised hunter released nine more shots and landed seven more. Time alive below 35 HP in the monster's area also rose from 239 to 316 seconds across the nine attempts. A drink counted only when the recorded item action coincided with a recovery of at least 20 HP. More healing still left long stretches of vulnerability.

### All six Greatbow styles

Monster columns give net HP removed in a single hunt. The last columns pool all three hunts for that style. Aerial's two standard releases both came against Rathian. Guild also fired all five against Rathian. These sparse samples make a style ranking unreliable.

| Style | Rathian | Diablos | Rajang | Net HP/min | Hits / releases | Drinks | Median third faint |
|---|---:|---:|---:|---:|---:|---:|
| Guild | 494 | 0 | 0 | 37.1 | 5/5 | 7 | 4:10 |
| Striker | 241 | 3 | 88 | 23.6 | 4/8 | 5 | 4:49 |
| Aerial | 397 | 24 | 0 | 37.6 | 2/2 | 2 | 3:51 |
| Adept | 407 | 0 | 140 | 37.1 | 4/9 | 13 | 5:06 |
| Alchemy | 7 | 20 | 7 | 2.7 | 1/6 | 0 | 4:33 |
| Valor | 24 | 2 | 365 | 24.2 | 5/11 | 8 | 4:38 |

- Guild recorded three steady events. Its Siegebreaker III made five contacts on Rathian. The adjacent HP drops totaled 198. Striker's Siegebreaker III missed. These were the only two Art releases, both from normally earned charge.
- Striker landed one follow-up against Rajang and recorded four Art charge boosts. Valor recorded 12 stances, three primed opportunities and one counter.
- Aerial recorded four air strikes with no jump contacts. Alchemy brewed once and never loaded a support shot. Both need better execution before assessing their mechanics.
- Adept recorded one evade per quest and no main-cohort counters. During recovery the target could move beyond the controller's ordinary 14.5 m range.

### Separate Adept check

Three additional hunts used a [counter-specific controller](../tools/greatbow_counter_trial.py). It prioritized the stick and replant after recovery, accepting targets up to 23 m for that brief opportunity. These hunts are separate from all comparisons above. Against Diablos the hunter evaded at 228.97 s, requested the counter at 231.75 s from 13.1 m, replanted at 231.92 s and registered a counter shot at 234.06 s. The next recorded 46 HP drop was at 234.23 s. This confirms execution. The successful input was already inside the old range, so the value of the extra range remains unknown.

## Comparison classes

Every class below used Guild style with one hunt per monster. The 13 melee classes pooled 29.4 net HP/min. Bow and both bowguns pooled 15.8. The monster columns again show net HP removed. Attack is the recorded equipment stat, which varies across weapon families.

| Class | Attack | Rathian | Diablos | Rajang | Net HP/min | Drinks | Median third faint |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bow | 195 | 0 | 54 | 49 | 7.9 | 5 | 3:50 |
| Charge Blade | 185 | 6 | 215 | 157 | 21.5 | 7 | 5:35 |
| Dual Blades | 185 | 0 | 47 | 61 | 5.7 | 20 | 6:29 |
| Great Sword | 185 | 160 | 264 | 109 | 34.1 | 10 | 5:16 |
| Gunlance | 185 | 30 | 88 | 99 | 12.8 | 11 | 5:40 |
| Hammer | 185 | 215 | 678 | 107 | 65.0 | 10 | 5:32 |
| Heavy Bowgun | 195 | 104 | 0 | 0 | 9.2 | 3 | 3:56 |
| Hunting Horn | 175 | 162 | 235 | 78 | 29.3 | 8 | 5:12 |
| Insect Glaive | 185 | 34 | 310 | 30 | 21.1 | 13 | 5:54 |
| Lance | 185 | 131 | 245 | 22 | 24.8 | 6 | 5:24 |
| Light Bowgun | 205 | 78 | 152 | 143 | 30.4 | 3 | 3:54 |
| Long Sword | 185 | 208 | 614 | 146 | 54.5 | 10 | 6:05 |
| Magnet Spike | 187 | 433 | 144 | 186 | 44.7 | 7 | 5:42 |
| Switch Axe | 185 | 114 | 392 | 106 | 35.9 | 13 | 5:42 |
| Sword and Shield | 185 | 118 | 120 | 252 | 31.2 | 9 | 5:13 |
| Tonfa | 105 | 28 | 71 | 58 | 8.8 | 16 | 5:33 |

## Test conditions and limitations

- Live scripted solo quests began in the target area on isolated test saves. Monsters moved freely. The controller used live position and action readings to send gamepad inputs. No manual player trials are included. The schedule comprised 18 Greatbow trials, 48 other weapon trials, nine previous-controller trials and three separate Adept checks.
- Hunters started at 100 HP with ten Mega Potions and five Cold Drinks on map 22. They wore level 4 Rathalos S armor for their weapon type, with no meals, charms, decorations or Palicos. First-line weapons were level 3 for Greatbow and Tonfa and level 7 for the other classes. Greatbow displayed 99 attack and 80% affinity. This setup leaves room for stronger builds and more capable play.
- Greatbow began with 50 Power Coatings Lv1. It used the preferred slot in 41 of 43 observations. Both uncoated observations were on Striker against Rajang. Bow used Power Coating Lv2 in 13/13 observations, Heavy Bowgun Normal Lv2 in 8/8 and Light Bowgun Normal Lv2 in 31/31. Bow started with 50 coatings and each bowgun with 99 rounds. Slot samples and release actions are separate counters. Contacts are associated by release order, so overlapping flight can affect attribution.
- Revised Greatbow hunters equipped Siegebreaker III, adding Dragonstake III and Heavenfall III where slots permitted. Meters started empty. Other classes and previous-controller hunts had no Arts equipped. This asymmetry and the uneven execution of class mechanics limit cross-weapon comparisons.
- The standard 0.8 s plant, 4.0 s draw, style-specific timing, movement lock and damage stayed unchanged. There were 68 starts, 41 releases, 26 reaction interruptions and one unresolved draw. Across 41 sampled release poses the largest measured boot drift was 0 cm and tip drift was 0.00109 cm. These measurements cover sampled poses only.
- Up to three clients ran concurrently. Elapsed times use the capture clock. The largest main-cohort sampling gap was 3.188 s. A waypoint detour around a rock was added during Valor's Diablos hunt and all travel time counted.
- Six setup attempts are listed separately in the data. Two Striker runs preceded the item-wheel correction, one Bow run repeatedly selected an already equipped coating, and three runs ended in recorder or HUD errors. None cleared. All scheduled conditions have a completed recording.
- The [audit script](../tools/audit_greatbow_high_rank.py) checks equipment, build, species, spawn area, Arts, the trial grid and quest outcomes. Run `python tools/audit_greatbow_high_rank.py <capture-directory> --output results.json` with the private capture set. The shared JSON omits saves and game files.

## Next test

Keep damage and draw timing fixed. First verify healing, charge recovery, burrow exits and replant decisions against Diablos in repeated 90-second windows from engagement. Then repeat full hunts with equivalent meals, 150 starting HP, appropriate Arts on both sides and multiple attempts per matchup. Compare clear rates before comparing successful clear times.

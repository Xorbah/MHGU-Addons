# Greatbow v0.2.0 | Second competitive balance audit

**Greatbow kept up on clears and fell behind on sustained damage.** It cleared 6 of 12 hunts, compared with 16 of 32 for the other classes. Its successful hunts took a median 10:27, about 67 seconds longer. Across all attempts it removed 57.4 HP per minute, 25% below the other classes' 76.8. The hunters averaged 2.33 and 2.41 faints respectively. Those small samples give little reason to claim a survival advantage.

Keep the slow draw and damage unchanged. The clearest next test is to improve low-health decisions and style execution, then repeat on more targets at several ranks. The results here reflect the automated hunters on one Low Rank matchup.

## Comparison across the roster

| Group | Clears | Median clear | Pooled net HP/min | Median run HP/min | Faints/hunt |
|---|---:|---:|---:|---:|---:|
| Greatbow, six styles | 6/12 | 10:27 | 57.4 | 61.1 | 2.33 |
| All 16 other classes | 16/32 | 9:20 | 76.8 | 83.2 | 2.41 |
| 14 original classes | 14/28 | 9:48 | 78.3 | 83.2 | 2.43 |
| Bow and both bowguns | 2/6 | 8:59 | 85.3 | 92.5 | 2.67 |
| Greatbow excluding Adept, diagnostic only | 4/10 | 10:18 | 67.5 | 62.6 | 2.40 |

The pooled rate divides total net monster HP lost by the full time spent across that group's hunts. Long attempts have more weight. The next column gives each hunt equal weight by taking the median of individual rates. Both include triple carts, monster recovery, pursuit and healing. These are changes in monster HP from all sources. They do not isolate weapon damage or remove incidental hits. Clear times include successful hunts only.

## All six Greatbow styles

| Greatbow style | Hunt A | Hunt B | Net HP/min | Faints A + B |
|---|---:|---:|---:|---:|
| Guild | 10:08 | Fail (129 HP) | 68.8 | 1 + 3 |
| Striker | Fail (225 HP) | Fail (372 HP) | 55.8 | 3 + 3 |
| Aerial | 10:28 | Fail (209 HP) | 69.8 | 2 + 3 |
| Adept | 26:41 | 22:29 | 35.0 | 2 + 2 |
| Alchemy | 9:05 | Fail (134 HP) | 76.9 | 2 + 3 |
| Valor | 10:27 | Fail (80 HP) | 66.7 | 1 + 3 |

Times are minutes and seconds. A failure is three faints, with the monster's remaining HP in parentheses. The two hunts are independent rolls. The game assigned 800, 860 or 920 starting HP. Greatbow faced 855 HP on average and the other classes faced 877.

- **Alchemy** had the fastest Greatbow clear and matched the other classes' pooled damage rate. Its other run ended with 134 HP left.
- **Adept** was the only style to clear twice. Its two hunts took 49:10 combined. During 19:09 of that time the hunter shared the monster's area with less than 35 HP. The controller avoids starting ordinary draws below that threshold. It triggered no counter shots. Excluding Adept raises the Greatbow rate to 67.5, still 12% below the comparison group, and reduces its clear rate to 4/10.
- **Striker** missed the most often, with 13 of 38 releases registering contact. The hunter earned Art charge 13 times and never spent it. These runs leave Striker's potential with Arts unresolved.
- **Aerial** had the best recorded shot contact rate at 17/23. Both hunts together produced nine air strikes without a confirmed jump contact. Valor triggered five counter shots and came within 80 HP on its failed run.

| Style | Starts | Releases with target contact | Same area below 35 HP | Recorded style activity |
|---|---:|---:|---:|---|
| Guild | 48 | 18/34 | 4:06 | 3 Steady Draw activations |
| Striker | 55 | 13/38 | 4:31 | 13 gauge boosts, 0 ripostes |
| Aerial | 27 | 17/23 | 3:25 | 9 air strikes, 0 jump contacts |
| Adept | 50 | 22/40 | 19:09 | 0 counter shots |
| Alchemy | 46 | 17/34 | 3:41 | 5 brewed, 4 support activations, 4 refunds |
| Valor | 49 | 19/37 | 6:56 | 24 stances, 8 primed, 5 counters |

The controller made 275 planting attempts. Of these, 206 reached release and 69 ended during a reaction. The native attack log and Greatbow release counter agreed in each hunt. A release with contact has one or more logged projectile contacts on the quest monster after that release and before the next. This grouping can misassign late impacts. It excludes hits on small monsters. The low-HP column excludes time at zero HP and time spent in different areas.

## Other classes

| Weapon | Hunt A | Hunt B | Net HP/min | Faints A + B |
|---|---:|---:|---:|---:|
| Bow | Fail (585 HP) | Fail (6 HP) | 65.6 | 3 + 3 |
| Charge Blade | Fail (403 HP) | Fail (361 HP) | 53.1 | 3 + 3 |
| Dual Blades | Fail (90 HP) | 10:22 | 86.8 | 3 + 2 |
| Great Sword | Fail (151 HP) | 11:14 | 81.6 | 3 + 2 |
| Gunlance | Fail (305 HP) | Fail (555 HP) | 37.3 | 3 + 3 |
| Hammer | 8:37 | 9:05 | 100.6 | 2 + 2 |
| Heavy Bowgun | 9:36 | Fail (91 HP) | 90.0 | 2 + 3 |
| Hunting Horn | Fail (554 HP) | 10:46 | 69.6 | 3 + 2 |
| Insect Glaive | Fail (202 HP) | Fail (247 HP) | 62.3 | 3 + 3 |
| Lance | 8:43 | Fail (271 HP) | 86.1 | 2 + 3 |
| Light Bowgun | 8:23 | Fail (54 HP) | 101.7 | 2 + 3 |
| Long Sword | 10:00 | 5:20 | 116.1 | 2 + 1 |
| Magnet Spike | 8:03 | 7:42 | 116.8 | 2 + 1 |
| Switch Axe | 8:17 | 11:03 | 92.1 | 1 + 2 |
| Sword and Shield | 10:43 | 12:08 | 75.3 | 2 + 2 |
| Tonfa | Fail (478 HP) | Fail (492 HP) | 32.3 | 3 + 3 |

All 16 comparisons used Guild style. Greatbow as a group trailed Bow (65.6), Heavy Bowgun (90.0) and Light Bowgun (101.7) in pooled net HP/min. Bow failed both hunts, once with only 6 HP left. Magnet Spike and Long Sword led this sample and cleared both times. Weapon-specific controller skill and the small number of trials preclude a player tier list.

## Ammunition verification

| Weapon | Starting load | Preferred slot samples | Standard releases with target contact |
|---|---|---:|---:|
| Greatbow | Power Lv 1 | 204/204 sampled (206 releases) | 106/206 |
| Bow | Power Lv 1 | 74/117 sampled (117 releases) | 86/117 |
| Heavy Bowgun | Normal Lv 2 | 189/189 sampled (189 releases) | 125/189 |
| Light Bowgun | Normal Lv 2 | 153/153 sampled (153 releases) | 122/153 |

The loadouts used 50 Power Lv 1 coatings on both bows and 99 Normal Lv 2 rounds on both bowguns. These are compatible direct-damage choices for this equipment and target. No claim of best-in-slot performance across weapon trees or monsters is implied. The Greatbow's launch counter recorded 204 slot samples across 206 release actions. All 204 were Power Lv 1. The other two releases have no separate slot sample.

Bow used Power Lv 1 on all 26 standard releases of hunt A. In B the selected slot changed from Power Lv 1 to None on the 48th standard release as the stack ran out. The hunter finished with 43 uncoated releases. The HUD showed 20 coatings at 4:47 and none at 7:07. The standard release count does not track every use of a coating. Neither bowgun needed the fallback in the accepted runs.

## Test conditions and limits

- **Encounter.** Two live solo attempts per class or style on Village 2-star Great Maccao, quest 206. Each hunter began in Area 5 with the freely moving target and followed it across areas. The second pass reversed the order. Setup retries sometimes ran later. Each launch used an isolated save. No monster staging, pausing, restarts for poor combat outcomes or changes to the player's hunter.
- **Time.** The recorder measured elapsed wall time from initial encounter sampling until confirmed death or the third faint. Startup, normal camp approach, rewards and return to town are outside this measure. Up to three clients ran concurrently at a target of 60 FPS. The largest gap between samples was 2.61 seconds. Machine load and route finding affect these figures. One Gunlance pursuit needed a waypoint around the Area 5 tent. Its lost time stays in the result. Greatbow spent 19.5% of the time apart from the monster versus 26.4% for the other hunters.
- **Gear.** Low Rank first weapon lines at Lv 4, except Greatbow and Tonfa at Lv 2. All five Rathalos pieces were Lv 3, gunner series 151 or blademaster series 150. No charm, decorations, meal or Palico support. Each hunter began with 100 HP and ten Mega Potions. This is a within-rank comparison. Rathalos armor comes later than this quest. The game reported attack 76 and affinity 80% on Greatbow, attack 120 on the other ranged weapons, 110 on stock melee weapons, 111 on Magnet Spike and 90 on Tonfa.
- **Inputs.** Automated gamepad controls used the live target position, action and hunter state. Greatbow used monster-specific opening selection and limited pivot. Other classes used their Guild attack routes. No Hunter Arts were activated. These scripts have unequal proficiency. The results cannot establish the ceiling of any class.
- **No combat changes.** The same Greatbow combat image ran in all accepted hunts. Its base plant and draw remain 24 and 120 ticks (0.8 and 4.0 seconds). Existing style timing and deliberate holds remain active. Across 203 recorded pose checks the largest measured boot shift was zero and planted tip drift was under 0.001 cm.
- **Outcome checks.** A clear requires zero target HP, the tracked actor's death action and the quest photo signal. In Lance A the hunter and target reached zero together. The observed hunter knockout counts alongside the clear. The capture stops at the outcome and does not verify rewards.

## Replacements and sensitivity

The [audit data](Greatbow%20full%20roster.json) lists every qualifying run and all 14 excluded recordings. Ten were stopped during setup or troubleshooting. Four reached a third faint with a loadout or controller problem. None of the excluded recordings was a clear.

| Replaced completed attempt | Reason | Effect if used in place of the repeat |
|---|---|---|
| Adept B | All 12 sampled shots were uncoated | Greatbow clears fall to 5/12 and pooled net HP/min rises to 60.2 |
| Bow B and Light Bowgun B | Two uncoated opening releases on Bow. Light Bowgun continued trying to fire an empty magazine after using all 99 rounds | Other classes still clear 16/32. Pooled rate falls to 74.0 |
| Tonfa A | The dedicated Tonfa combat resources were missing | Replacing this run as well as Bow and Light Bowgun gives 16/32 and 74.1 HP/min |

The earlier Magnet Spike attempt lacked its movement and attack animations. The accepted runs verify the weapon's HUD and live attack motions. Tonfa's accepted runs verify the dedicated body animation bank and hit resources. Only isolated test installations received these additional files. The five combat decision modules had identical hashes across qualifying trials. Recorder revisions changed ammo inputs during calibration and the repeat runs.

## Rechecking the results

The [full-hunt reader](../tools/audit_greatbow_full.py) takes the local capture directory containing the schedule, sampled observations and native logs. Run from the Greatbow directory with the private captures available.

```sh
python -B tools/audit_greatbow_full.py <capture-directory> --output "docs/Greatbow full roster.json"
python -B -m unittest discover -s tests -p "test_*.py"
```

The [style controller](../tools/greatbow_full_hunt.py) returns test inputs. It is separate from the combat module. Saves, game assets and raw captures remain in the local test workspace. The [earlier competitive audit](Greatbow%20competitive%20audit.md) used short combat windows and different equipment. Its rates are not directly comparable.

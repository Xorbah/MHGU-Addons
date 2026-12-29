# Greatbow competitive audit · v0.2.0 development build

**Greatbow finished between Bow and Heavy Bowgun in total HP removed. It fell below the median of the eight original classes tested on all five monsters in every matchup.** Across the five primary trials, net HP loss totaled 197 for Greatbow, 171 for Bow and 213 for Heavy Bowgun. All six original melee classes finished above 500. Greatbow fainted four times. Bow fainted twice and Heavy Bowgun five times. I would keep the current damage values and investigate how often the hunter can safely finish a draw before signing off on balance.

**Scope.** 88 automated solo openers in MHGURecomp. We tested 17 classes twice on High Rank Rathian with two armor setups, took 11 of those classes to four more monsters and repeated both bows without coatings on all five. Each trial lasted 90 seconds. The comparisons below use one run per weapon, target and setup. These are opening exchanges with freely moving monsters. They cannot establish full-hunt clear times or an expert tier list.

## Five-monster comparison

Each cell shows the target's **net HP loss** after recovery. Median progress uses each monster's actual starting HP and gives each matchup one vote. The list follows the test plan. Faints are summed across five separate hunts per weapon.

| Weapon | Rathian | Glavenus | Diablos | Rajang | Valstrax | Total | Median progress | Faints |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Greatbow | 74 | 41 | 29 | 6 | 47 | 197 | 0.83% | 4 |
| Bow | 50 | 55 | 16 | 39 | 11 | 171 | 0.70% | 2 |
| Heavy Bowgun | 0 | 8 | 30 | 76 | 99 | 213 | 0.55% | 5 |
| Great Sword | 153 | 196 | 0 | 168 | 137 | 654 | 3.08% | 0 |
| Long Sword | 136 | 132 | 76 | 203 | 90 | 637 | 2.98% | 2 |
| Dual Blades | 5 | 126 | 175 | 148 | 120 | 574 | 2.69% | 1 |
| Hammer | 415 | 63 | 223 | 15 | 203 | 919 | 3.50% | 1 |
| Lance | 82 | 58 | 143 | 120 | 121 | 524 | 2.08% | 2 |
| Charge Blade | 217 | 110 | 0 | 165 | 40 | 532 | 2.41% | 1 |
| Magnet Spike | 0 | 0 | 0 | 0 | 0 | 0 | 0.00% | 2 |
| Tonfa | 12 | 14 | 25 | 0 | 11 | 62 | 0.28% | 2 |

The first 45 seconds include setup and any early interruptions. HP lost adds every observed decrease, including damage from other creatures or the environment. HP regained adds every increase. Time apart includes area changes and time back at camp. Hunter HP lost counts repeated damage after healing. A faint can reduce that total by removing the hunter from danger.

| Weapon | Attack | Affinity % | HP lost by 45 s | HP lost by 90 s | HP regained | Seconds apart | Hunter HP lost | Faints |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Greatbow | 84 | 80 | 195 | 197 | 0 | 111 | 635 | 4 |
| Bow | 180 | 0 | 122 | 171 | 0 | 23 | 737 | 2 |
| Heavy Bowgun | 180 | 0 | 232 | 233 | 20 | 87 | 683 | 5 |
| Great Sword | 170 | 0 | 284 | 654 | 0 | 0 | 759 | 0 |
| Long Sword | 170 | 0 | 503 | 637 | 0 | 7 | 581 | 2 |
| Dual Blades | 170 | 0 | 529 | 574 | 0 | 30 | 588 | 1 |
| Hammer | 170 | 0 | 664 | 919 | 0 | 5 | 601 | 1 |
| Lance | 170 | 0 | 244 | 524 | 0 | 19 | 573 | 2 |
| Charge Blade | 170 | 0 | 368 | 532 | 0 | 0 | 734 | 1 |
| Magnet Spike | 172 | 0 | 0 | 0 | 0 | 64 | 493 | 2 |
| Tonfa | 90 | 0 | 46 | 62 | 0 | 55 | 581 | 2 |

### Where the gap opens

Each peer value is the median for the eight original classes tested on all five quests. The full ten-peer comparison, including Magnet Spike and Tonfa, is also in the JSON. The 45-second columns use gross loss. The 90-second columns use net loss after recovery.

| Target | Greatbow 45 s | Peers 45 s | Greatbow 90 s | Peers 90 s | Greatbow progress | Peer progress |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rathian | 74 | 75.5 | 74 | 109.0 | 1.64% | 2.53% |
| Glavenus | 41 | 68.0 | 41 | 86.5 | 0.90% | 1.90% |
| Diablos | 29 | 23.0 | 29 | 53.0 | 0.52% | 0.97% |
| Rajang | 6 | 50.0 | 6 | 134.0 | 0.11% | 2.50% |
| Valstrax | 45 | 84.5 | 47 | 109.5 | 0.83% | 1.89% |

Greatbow was close to the peer median at 45 seconds on Rathian and ahead on Diablos. It had already fallen behind on the other three. Across all five runs, the monsters lost 195 HP in the opening halves and just 2 HP in the closing halves. No Greatarrow contact was recorded in the closing halves. Greatbow spent 111 seconds apart from its targets across 450 seconds of testing. Lance and Charge Blade went from 244 and 368 HP lost at halfway to 524 and 532 HP by the end.

Including all ten peers, Greatbow trailed the median on three of five monsters. It edged above the median on Rathian and Diablos. In a separate check for uneven game speed, excluding original-class runs below 50 logged ticks/s left four to seven peers per monster. Greatbow still trailed their median percentage on every target. The main tables retain every run.

## Draw reliability

| Target | Starts | Interrupted | Fired | Hit | Power coated | HP lost near contact | Total HP lost | Faints |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rathian | 4 | 3 | 1 | 1 | 0 | 74 | 74 | 1 |
| Glavenus | 4 | 3 | 1 | 1 | 0 | 32 | 41 | 1 |
| Diablos | 1 | 0 | 1 | 1 | 1 | 29 | 29 | 1 |
| Rajang | 4 | 3 | 1 | 0 | 1 | 0 | 6 | 1 |
| Valstrax | 4 | 3 | 1 | 1 | 1 | 45 | 47 | 0 |

The hunter fired after **5 of 17** Greatbow draws. Four arrows connected. All 12 remaining draws ended in hunter reactions. Only 180 of the 197 HP lost coincided with a recorded Greatarrow contact within 0.15 seconds. Rajang lost 6 HP without a Greatarrow hit. Counting every HP drop as weapon damage would credit the miss.

A normal plant takes 0.8 seconds and the pull takes four seconds. The five measured releases took 4.797–4.875 seconds. The pivot reached the nominal 35° limit. The pose trace recorded zero boot drift and at most 0.00101 cm of lower-tip error through release. These checks cover completed shots. An interruption can move the hunter.

### Both bows without coating attempts

Both bows carried Power Coating Lv1 in the primary trials. Greatbow loaded it on three of five shots. Bow fired uncoated after failed application attempts. Heavy Bowgun used Normal S Lv2. The follow-up trials disabled coating attempts for both bows and verified the unloaded slot throughout. They also removed application time, so changes between sets cannot be attributed solely to coating strength.

| Target | Greatbow starts | GB hits | GB shots | GB net HP | Bow hits | Bow volleys | Bow net HP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rathian | 7 | 1 | 1 | 0 | 4 | 7 | 0 |
| Glavenus | 4 | 1 | 2 | 38 | 4 | 7 | 23 |
| Diablos | 7 | 1 | 1 | 68 | 4 | 4 | 46 |
| Rajang | 5 | 2 | 2 | 196 | 6 | 7 | 69 |
| Valstrax | 6 | 0 | 0 | 10 | 8 | 11 | 78 |

Greatbow's median net progress was **0.81%** against Bow's **0.82%**. Greatbow led 312 to 216 in total net HP removed. Excluding Rajang changes that to 116 against 147. Its two 98-HP hits there explain the aggregate lead. On Valstrax, it released zero of six draws. Both results stay in the comparison.

Across the ten stronger-armor Greatbow runs, 46 draws produced 11 shots and nine hits. Reactions ended 32 attempts and three were unresolved. The biggest observed loss of opportunity came before release. This could reflect the controller's timing, weapon commitment or both.

## All 17 classes on Rathian

The primary setup used undecorated Neset armor at Lv 6. The diagnostic pilot used Rathalos S at Lv 3, with its own skills, earlier pin handling and repeated failed attempts to apply a Bow coating. Every pilot hunter fainted once. Rathian recovered 807 of 1,214 HP lost in that set. Pilot results are separate from the five-monster totals.

| Weapon | Main HP lost | Regained | Net | Weapon actions | Faints | Pilot HP lost | Regained | Faints |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Greatbow | 74 | 0 | 74 | 6 | 1 | 15 | 0 | 1 |
| Bow | 50 | 0 | 50 | 13 | 0 | 6 | 0 | 1 |
| Heavy Bowgun | 20 | 20 | 0 | 17 | 1 | 0 | 0 | 1 |
| Great Sword | 153 | 0 | 153 | 12 | 0 | 83 | 83 | 1 |
| Long Sword | 136 | 0 | 136 | 13 | 1 | 133 | 133 | 1 |
| Dual Blades | 5 | 0 | 5 | 2 | 1 | 119 | 119 | 1 |
| Hammer | 415 | 0 | 415 | 35 | 0 | 153 | 153 | 1 |
| Lance | 82 | 0 | 82 | 13 | 1 | 67 | 0 | 1 |
| Charge Blade | 217 | 0 | 217 | 22 | 1 | 84 | 84 | 1 |
| Magnet Spike | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 1 |
| Tonfa | 12 | 0 | 12 | 6 | 1 | 18 | 0 | 1 |
| Sword and Shield | 59 | 0 | 59 | 5 | 1 | 17 | 17 | 1 |
| Light Bowgun | 22 | 22 | 0 | 9 | 1 | 38 | 0 | 1 |
| Switch Axe | 29 | 0 | 29 | 4 | 1 | 201 | 0 | 1 |
| Gunlance | 37 | 37 | 0 | 7 | 1 | 38 | 0 | 1 |
| Hunting Horn | 65 | 65 | 0 | 4 | 1 | 84 | 84 | 1 |
| Insect Glaive | 99 | 0 | 99 | 6 | 0 | 158 | 134 | 1 |

Weapon actions count sampled transitions into the standard weapon action group, including draws, reloads and setup. Magnet Spike logged its own cutting action even when this count was zero. Its controller did not demonstrate a reliable damage rotation. Treat its numbers as inconclusive. All rows stay visible. The eight-class comparison above uses only original classes.

On Rathian alone, Greatbow's 74 net HP exceeded the 54.5 median for all 14 original classes. Six original classes removed more and eight removed less. The eight original classes in the five-target set had a higher Rathian median of 109. The choice of comparators matters. The six additional classes have no results on the other four monsters.

## How to interpret the test

- All hunters used Guild Style, 100 starting HP, no meal, Palicoes, decorations, talisman or Hunter Arts. The test used copies of the same hunter. The launcher started each hunter in the target area and issued virtual gamepad inputs using observed position, camera, HP and action state. Monsters could move, attack and leave. No damage, HP, forced monster motion or target freeze commands were used.
- The five Village quests were 807, 910, 1002, 1006 and 1020. Hunters carried ten Mega Potions and, for the two desert hunts, five Cool Drinks. The clock includes item use, approach, healing, knockdowns, faints and pursuit. The reader takes samples through 90 seconds from first shared area and discards overtime.
- Gear used line 1 at Lv 7 for the stock classes and Magnet Spike, and line 1 at Lv 3 for Greatbow and Tonfa. Five matching pieces were checked in the live equipment slots, using the appropriate gunner or blademaster version. This is a comparison of specific staged loadouts. Rank, armor defense, damage formulas, affinity, sharpness and skill benefits differ. The stronger armor is above quest rank.
- Basic melee button sequences and ranged distance rules have different weaknesses. They do not model expert guards, deliberate counters, optimized resource cycles, elemental builds or coordinated team play. Monster HP rolls and behavior vary. The same quest does not guarantee the same openings.
- Clients ran concurrently with a 60 fps cap. Logged move markers spanned 35.4–59.2 ticks/s across the stronger-armor runs. The longest interval between recorded observations was 1.80 s. Brief changes between samples can be missed. Projectile contacts use the target actor and count each launch with at least one contact once, including multi-arrow volleys.

## Release decision

**Hold class-wide tuning.** Keep the slow plant, four-second pull, pivot, movement lock, affinity and shot damage intact. A hit can already swing an opening. A raw buff would reward favorable openings without helping a hunter who never fires.

The next decision needs repeated, rank-appropriate full hunts with practiced hunters. Start with Rathian, Rajang and Valstrax. Rotate Greatbow, Bow, Heavy Bowgun and Great Sword across the same players and quests. Verify coating compatibility and actual ammo use before timing. Include failed hunts, report clear times separately for successful attempts, and record faints, interrupts per draw, landed shots, HP loss by source and time spent away from the target. Compare normal play with deliberate punish windows after recovery animations or knockdowns. If a gap persists when the hunter picks openings well, test a narrow change to recovery after a successful Brace before adjusting shot power.

The [per-run measurements](Greatbow%20competitive%20audit.json) contain no saves or player identifiers. The [offline reader](../tools/audit_greatbow_roster.py) checks target, equipment, controller consistency, cohort completeness and duplicate cells. With local capture pairs, run `python tools/audit_greatbow_roster.py CAPTURE_DIRECTORY --output results.json`. The [melee inputs](../tools/greatbow_roster_tactics.py) and [ranged inputs](../tools/greatbow_field_tactics.py) describe the test hunters. The game, saves and local recorder are separate.

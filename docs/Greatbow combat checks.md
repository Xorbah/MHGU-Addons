# Greatbow combat checks

## Faultbreaker against Rathian

Automated Guild openings in quest 828 on isolated hunter saves. The game placed Rathian 21 m in front of the hunter once (14.5 m for the final five trials), then allowed her to move and attack. Each row shows one encounter. These runs test the firing rules and equipment interactions. They cannot establish a sustained damage ranking.

| Test | Attack | Affinity | Motion | Raw power | Hits / shots | HP removed |
|---|---:|---:|---:|---:|---:|---:|
| Original, empty pouch | 130 | 0% | 165 | — | 1 / 1 | 142 |
| Original, Powercharm + Powertalon | 145 | 0% | 165 | — | 1 / 1 | 142 |
| Scaled, empty pouch | 130 | 0% | 165 | 215 | 1 / 1 | 142 |
| Scaled, Powercharm + Powertalon | 145 | 0% | 165 | 239 | 1 / 1 | 158 |
| Scaled, Rathalos S Gunner armor | 145 | 0% | 165 | 239 | 1 / 1 | 158 |
| Scaled, Attack decorations | 140 | 0% | 165 | 231 | 1 / 1 | 152 |
| Scaled, Expert decorations | 130 | 10% | 165 | 215 | 1 / 1 | 142 |
| Precision attempt 1 | 130 | 0% | 165 | — | 0 / 1 | 0 |
| Precision attempt 2 | 130 | 0% | 175 | — | 0 / 1 | 0 |
| Overdraw attempt 1 | 130 | 0% | 190 | — | 0 / 1 | 0 |
| Overdraw attempt 2 | 130 | 0% | 190 | — | 0 / 1 | 0 |
| Held to the limit | 130 | 0% | 132 | 172 | 1 / 1 | 114 |
| Queued, Powercharm + Powertalon | 145 | 0% | 165 | 239 | 1 / 1 | 158 |
| Queued, Rathalos S Gunner armor | 145 | 0% | 165 | 239 | 1 / 1 | 158 |
| Queued, Sprinter decorations | 130 | 0% | 165 | 215 | 1 / 1 | 142 |
| 14.5 m, queued control | 130 | 0% | 165 | 215 | 1 / 1 | 142 |
| 14.5 m, precision input 1 | 130 | 0% | 165 | 215 | 1 / 1 | 142 |
| 14.5 m, overdraw input 1 | 130 | 0% | 165 | — | 0 / 1 | 0 |
| 14.5 m, precision input 2 | 130 | 0% | 165 | — | 0 / 1 | 0 |
| 14.5 m, overdraw input 2 | 130 | 0% | 190 | 247 | 1 / 1 | 163 |

Original rows use the previous build. Scaled rows isolate the damage fix. The remaining rows use the combined charge and damage build. The raw power counter was added after the original runs and only updates on contact. Every attack in this table is uncoated. The empty pouch runs remove both attack items. The two Rathalos S rows use the Gunner set. The motion column shows the attack percentage at release, even for a miss. Decoration tests use Neset Gunner armor.

## What changed

- In the original build, both 130 and 145 effective attack dealt 142 HP. With attack scaling, the same openings dealt 142 and 158 HP. Attack decorations gave 140 attack and a 152 HP hit. Expert raised the hunter's recorded affinity to 10%. A single arrow does not measure critical frequency.
- Stamina at full draw started from 600 internal units and reached about 312 normally or 456 with Sprinter decorations. The game handles the drain. Neither stamina comparison was a damage test. Earlier talisman-only attempts failed to establish skill activation and are excluded from the conclusions.
- Position samples stayed at a single point during each measured plant and draw, at centimeter resolution. Interruptions can end a plant. Audio checks cover the scheduling of the two cues, not their audible mix.

## Release timing

The first precision attempt reached tick 7 and missed the seven-tick window. The second precision attempt had a motion value of 175. Both overdraw attempts reached 190. None of those four timing shots connected at 21 m. The forced shot fired after tick 89 for 114 HP. The hunter had stamina remaining, so the hold limit triggered this release. Empty-stamina behavior was tested separately with compiled game code.

The final queued item and armor runs each dealt 158 HP. On the final Sprinter run the hunter had 459 stamina units left at release, compared with about 314 in the two attack-boosted runs. All three used a standard 0.8-second plant and 4-second draw.

The five closer attempts also recorded the actual projectile creation counter. Each spawned one greatarrow. The first two timed inputs at 14.5 m came early, so they used normal power. The second overdraw at 14.5 m connected for 163 HP, compared with 142 for the queued shot. The second close precision attempt released late and missed. The game registered the precision bonus on one of four attempts across both distances, but that arrow did not connect. No precision hit damage was measured. The first four timing attempts at 21 m recorded release and contact counts only. Their data cannot distinguish a missed projectile from a failed launch.

## Coverage

The native combat tests passed with two load addresses. A separate host test ran 107,892 checks over 111 ranks, 55 named forms and six styles. It checked normal, timed, exhausted and piercing shots under attack modifiers. These are calculations, not live hunts. The native tests also checked the forced release with empty stamina and the maximum hold with stamina remaining.

Critical Boost, Weakness Exploit, Focus, elemental and status modifiers, part breaks, range multipliers and multiplayer still need targeted tests. The first five weapon families now scale with attack, so repeat their previous full damage comparisons before balancing them.

[Firing and upgrade guide](Greatbow%20forge%20guide.md)

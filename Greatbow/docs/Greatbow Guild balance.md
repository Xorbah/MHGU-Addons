# Greatbow v0.2.0 experimental Guild balance

## What changed

These are local test builds. The normal native builder still produces the previous control image. Each experiment changes one part of a Guild shot. The other five styles, Hunter Arts, specialized moves, affinity, coatings, stamina and pivot are outside this pass. The hunter remains planted for 24 simulation ticks of setup and 120 ticks of normal draw, or 4.8 seconds total at 30 ticks per second. Existing weapon-specific draw times still apply.

| Image | Isolated change | Important limits |
| --- | --- | --- |
| Control | Existing combat, byte-for-byte match to the prior native image | Existing Perfect Brace credit still applies |
| Damage | Standard motion value 165 → 180, precision 175 → 195 | Queued releases receive standard damage. Overdraw, dedicated precision perks, strain and exhaustion retain their values. |
| Velocity | Standard flight multiplier 1.00 → 1.15 on all three axes | Existing 1.25×, 1.5× and 2× projectile families retain their multipliers. No aim correction. |
| Recovery | Standard follow-through 32 → 26 ticks, saving 0.20 seconds | Perfect Brace still subtracts eight ticks. Faster family recoveries, overdraw and exhaustion retain their existing timing. |

The damage experiment gives an ordinary precision release a higher motion value than Guild overdraw (190) and the Seregios precision shot (190). That changes the incentive to hold the string and the value of a weapon perk. Revisit both before adopting this profile.

## Evidence from native combat

The four linked ARM modules passed the native validation suite at two relocation addresses. All 21 listed-attack final evolutions gained power on a buffered ordinary shot in the damage profile. For example, Adamant Spine at 140 attack went from 231 to 252 before hit zones and critical rolls. The three dedicated perk fixtures retained their power. All 24 power results matched control on both other profiles. The launch checks also read all three velocity components directly and the recovery checks verified the queued replant boundary with and without Perfect Brace.

## Hunt method

One full attempt per image against each of three freely moving High Rank monsters. The scripted Guild hunter used a level 3 Petrified Greatbow, 99 attack, 80% affinity, level 4 Rathalos S armor, 50 Power Coatings Lv1 and the same Art loadout. Each isolated save started at camp. The hunter used an Ancient Potion, plus a Cold Drink on the desert map, and entered combat at 150 HP. Tests ran concurrently on the same machine, with up to four test clients. Monster HP rolls, behavior, attack openings and frame delivery varied. These are automated solo hunts, with no manual comparison.

Net HP is starting monster health minus final health. It includes all sources of HP loss and any monster healing. The rate uses pooled wall time from camp, including travel and carts. Target contacts count projectile impact log entries for the quest monster, including any that precede the move log on the same frame. Multi-hit Arts can contribute several contacts. A contact count is not an accuracy percentage. The release sample records the committed motion and recovery once per observed recovery. Immediate interruption can hide this sample. No previous hit value is carried forward.

## Results

All 12 attempts ended on the third faint. There were no clear times to compare. Each profile had three runs. No translation was measured in the sampled stable planted poses, at the recorder's rounded coordinate precision. This is a hunter-position check. The trial did not independently track the weapon tip.

| Profile | Draws started | Reaction interruptions | Releases | Target contacts | Gross HP lost | Net HP lost | Net HP/min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 16 | 6 | 10 | 6 | 494 | 494 | 25.8 |
| Damage | 25 | 14 | 11 | 8 | 569 | 547 | 26.0 |
| Velocity | 19 | 9 | 10 | 4 | 172 | 172 | 8.6 |
| Recovery | 19 | 4 | 14 | 7 | 625 | 436 | 21.2 |

### Net HP removed per quest

| Monster | Control | Damage | Velocity | Recovery |
| --- | ---: | ---: | ---: | ---: |
| Rathian | 81 | 0 | 0 | 197 |
| Diablos | 128 | 267 | 172 | 238 |
| Rajang | 285 | 280 | 0 | 1 |

**Damage** increased the committed motion value to 180 on ten releases. The eleventh was exhausted at 132. No live release demonstrated the new 195 precision value, which passed the native fixture. Damage improved on Diablos and was nearly flat on Rajang. Against Rathian neither arrow made contact. The monster recovered the 22 HP lost to other sources.

**Velocity** passed the native launch tests. The scripted hunter made just one release against Rajang. The results provide little evidence about how flight speed affects accuracy. There was no separate live measurement of velocity.

**Recovery** registered six standard releases with the shorter 26-tick recovery. It had the most releases and gross HP loss, but Rathian regained 189 HP. Two of the seven Diablos releases were Hunter Arts. One Rathian contact appeared in the log before the first move entry and is included in the target count. One control and one recovery shot lacked a sampled recovery frame. Across all profiles 45 releases were logged and 43 had a recovery sample.

## Decision

Keep the existing build as the default. The field differences are too noisy to establish a winner or compare the Greatbow to other classes. Across all four profiles the hunter began 79 draws and lost 33 to reactions. Another draw did not result in a confirmed release or reaction. Recovery happens after firing, so it cannot directly save a draw already interrupted.

For the next pass, repeat control and ordinary damage with the same attack selection, then separately test release timing on matched monster openings. Track completion rate, interruptions, forced releases and target HP loss per opening. Include a lower-rank matchup with known clears and a manual hunter check. Keep the slow draw, plant lock and pivot. Preserve a reason to use overdraw and the Seregios perk before enabling any precision bonus by default.

## Reproduction

* From the Greatbow directory, use the existing native builder inputs and a different empty output path per profile. Pass `--greatbow-balance control`, `damage`, `velocity` or `recovery` to `tools/build_tonfa_native.py`. Omitting the option selects control. The three experiments use link-time optimization for the two Greatbow combat units to stay inside the resident slot. The linker size limit remains in force.
* Run `tools/validate_tonfa_native_module.py` on each output and save its report as `validation.json` under the corresponding profile directory. Keep the original game installation separate from all four test directories.
* Build the lab-only feedback module with `GB_GUILD_TRIALS=1 bash "Greatbow Feedback/build.sh" "$stage"`. The three additional mappings require exact native sizes and hashes. Normal feedback builds decline those images. Recheck symbol addresses before accepting a different image.
* For host checks, compile `tests/greatbow_balance.c` with `module/greatbow.c` and `-lm`. Run once without macros, then once each with `-DGB_TEST_DAMAGE`, `-DGB_TEST_VELOCITY` and `-DGB_TEST_RECOVERY`. Combining profiles is a compile error.
* To audit an existing lab capture, run `python -B tools/audit_greatbow_balance.py "$trial" "$results"`. It needs the four native reports, the cohort manifest, the prepared hunter recordings with release snapshots at row index 31, and matching game logs. The public [anonymized results](Greatbow%20Guild%20balance.json) exclude saves and raw game logs.

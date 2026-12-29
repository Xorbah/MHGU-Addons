# Greatbow v0.2.0 test hunter clears

**Six clears in six attempts, with zero faints.** Both Greatbow runs landed five shots. Great Maccao escaped to its nest in the first run, recovered 111 HP and died after 2:49. In the second it died in the starting area after 1:07. Heavy Bowgun was fastest in both sets. Two runs per weapon give little precision, especially when area transitions account for so much of the difference.

These are automated solo runs on freely moving Great Maccao in Village 2★ *Vaulting Outlaw* (quest 206). Each isolated hunter used Guild Style, no Palicoes, no meal or Arts, 100 starting HP, ten Mega Potions and five pieces of armor series 1067 at Lv 6. Adamant Spine, Petrified Bow Lv 11 and Petrified Cannon Lv 11 were staged on separate copies. **These are late-game loadouts in Low Rank.** They test whether the controller can finish a hunt. They cannot establish starter weapon balance.

## Repeated results

| Weapon | Run | Starting HP of target | HP lost | HP recovered | Time to defeat | Time apart | Hits / releases | Hunter HP lost | Rolls | Faints |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Greatbow | 1 | 800 | 911 | 111 | 2:49 | 0:42 | 5 / 7 | 19 | 2 | 0 |
| Greatbow | 2 | 860 | 860 | 0 | 1:07 | 0:00 | 5 / 8 | 6 | 0 | 0 |
| Bow | 1 | 860 | 860 | 0 | 3:57 | 1:09 | 20 / 25 | 52 | 7 | 0 |
| Bow | 2 | 860 | 970 | 110 | 2:35 | 0:43 | 25 / 27 | 16 | 3 | 0 |
| Heavy Bowgun | 1 | 860 | 994 | 134 | 2:26 | 0:47 | 28 / 33 | 21 | 2 | 0 |
| Heavy Bowgun | 2 | 860 | 860 | 0 | 1:06 | 0:00 | 22 / 24 | 20 | 1 | 0 |

Timing starts when the hunter and target first share Area 5. The clock includes pursuit and ends when target HP reaches zero. It excludes the return countdown. Each clear also required the same monster's death action and the game's quest photo request. HP lost counts every observed loss, including other creatures and the environment. A volley counts once if any projectile contacts the target before the next release. Rolls count entries into the hunter's roll animation. They do not prove an attack was avoided.

Greatbow had Power Coating Lv1 loaded on 15 of 15 releases. Bow had Power Coating Lv1 loaded on 52 of 52 releases. Heavy Bowgun had Normal S Lv2 loaded on 57 of 57 releases.

## Greatbow checks

| Run | Starts | Releases | Interrupted | Unresolved | Median plant to shot | Largest pivot | Boot drift | Tip error |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 7 | 6 | 1 | 4.797 s | 35.0° | 0 cm | 0.00049 cm |
| 2 | 9 | 8 | 1 | 0 | 4.804 s | 35.0° | 0 cm | 0.00050 cm |

The pose trace measures each boot against its position at the start of the draw, and the lower limb tip against the planted contact point, through the firing frame. The largest pivot is measured from the initial heading. The 35° limit is quantized to game angle units. The 0.8-second plant, four-second pull, movement lock, pivot speed and weapon power were unchanged.

In the first measured Greatbow run the monster lost its final 14 HP during a new draw. No Greatarrow contact was recorded for those 14 HP. The queued release happened after the quest photo request and is excluded. In the second run, five contacts coincided with drops of 194, 194, 155, 194 and 123 HP, covering the full 860 HP.

## What changed

- The earlier progression build was paired with a feedback module that rejected it. That disabled the HUD and pivot. The rebuilt module in the isolated development profile checks the exact size and SHA-256 of either supported image, then selects its verified impact sound and dust addresses. Both images share the hunter state location and stride. Unknown builds still fail closed.
- The test hunters draw before closing to attack. The scripted approach thresholds are 14.5 m for Greatbow, 10 m for Bow and 13.5 m for Heavy Bowgun. The hunters use shorter distances against a sleeping target. They roll away from close pressure, react to selected windups and approach a sleeping Great Maccao below the ridge before attacking. Bow and Heavy Bowgun adjust the camera. Greatbow uses the normal left stick during the draw and retains its timed Brace logic. The controller reads live positions to choose inputs. These are assisted test runs. Human play may produce different times.
- The first tuning pass changed the approach to the nest during combat. Its three kills are excluded. Both measured sets used the same recorded tactics file and independent saves. They are labeled Clear2 and Clear3 in the measurements. Three clients ran concurrently at a target of 60 fps. Each timer uses elapsed wall time. The game chose each monster's initial HP. No target hold, forced action, pause or HP edit was used.
- The analyzer checks the loaded slot at release, treats a Heavy Bowgun shot and its immediately following recoil as one event, and reconciles the sample count with game launch logs. Post-clear launches and contacts are excluded.

## Reproduction and next step

The [tactics](../tools/greatbow_field_tactics.py) produce controller inputs for the local hunt recorder. The recorder, saves, proprietary game data and raw logs remain outside this repository. Run `python tools/audit_greatbow_hunts.py --repeated` followed by the six recording paths grouped in sets of three, each with its adjacent `.log`. Run `python tests/test_hunt_audit.py` to exercise the analyzer and tactics. The [measurements](Greatbow%20repeat%20clears.json) include the individual release poses.

Return to the [rank-specific trials](Greatbow%20campaign%20trials.md) with appropriate equipment. Start with multiple starter Great Maccao attempts and keep failed runs in the clear rate. Retest Zinogre and Valstrax once the hunters can survive at the intended rank. The desert runs need heat protection.

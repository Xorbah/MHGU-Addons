# Greatbow Hunter Style checks

The test build used Faultbreaker and the normal Greatbow combat hooks in MHGURecomp. The controller inputs were scripted on isolated saves. Adept faced a freely moving Rathian. For the other styles, the game held Rathian in place and restored health to make repeated contacts easier to compare. The recorded hits below are examples, not average damage or clear times. The attack values before a hit and the damage actually dealt are different measurements.

| Style | Observed in a live hunt |
|---|---|
| Guild | Steady Draw retained 190 motion value through at least tick 70, beyond the normal tick-60 strain point. The arrow dealt 116 damage. Another attempt exhausted stamina and correctly dropped to 132 motion value. |
| Striker | A queued shot dealt 100 damage. Both Art meters received 30 extra charge before normal credit filled them to 250. The A follow-through connected for another 23 damage. |
| Aerial | A manually released shot dealt 100. Tapping A triggered a contact vault. The jumping strike hit for 14 and Rathian's buildup went from 0 to 30. The precision replant reached 210 motion value and dealt 128. A separate early-release vault led to a 200-motion-value shot for 122 damage. |
| Adept | A freely moving Rathian triggered the game's perfect evade and run-out. The next plant reached release in about 2.25 seconds of recorded time. Its queued 180-motion-value counter connected and Rathian lost 106 HP. |
| Valor | The stance shot dealt 100 and primed one quick replant. The next shot dealt 110 to the same body part. A further attempt with insufficient stamina fell to 132 motion value. |
| Alchemy | A held arrow brewed one dose even though it missed. A on the next draw loaded it. The shot hit for 100 and the hunter's stamina rose from about 53 to 78 out of 100, including normal regeneration between samples. |

The sampled planted positions and headings stayed fixed during the successful draws. The initial scripts sometimes held the button too long under load or tried another shot without recovering. Those shots lost their bonuses at exhaustion. Repeated Aerial chaining can still run the stamina bar dry. A full mount, multiplayer synchronization and overall style balance remain unverified.

## Repeatable checks

The compiled combat hooks passed tests at two load addresses. These included ordinary rolls, perfect-evade expiry, one-shot follow-ups, stance misses, repeated projectile contacts, Art caps, interrupted and exhausted draws, and support recipients at 12 metres, beyond 12 metres and in another area. The ally tests used simulated hunters. The attack calculation also passed 107,892 checks across all 111 ranks and six styles.

The source checks are in `MHGU_Frontier_Weapons/tools/validate_tonfa_native_module.py`. Recorded inputs, combat samples, game logs, build checks and the previous profile module are in `work/greatbow-hunt-01/style-expansion` under the development folder. The tested module is `local-native-wn8LpFmU` with SHA-256 `1201d37bf96dedff02f4a13f3d500fbfae5ec3cdcf2a9c3db253ab5539dbd959`.


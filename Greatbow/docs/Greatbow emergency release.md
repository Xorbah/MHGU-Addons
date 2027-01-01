# Greatbow Emergency Release

The local `emergency90` trial builds on [final-second draw armor](Greatbow%20draw%20armor.md). The public installer is unchanged.

## Controls and commitment

Hold **R** to plant and draw. The timer starts when the game accepts the plant. The hunter stays rooted and can use the existing planted pivot.

* **Before 1.5 seconds**, letting go queues the existing full shot. Repeated release requests cannot turn that tap into an emergency shot.
* **From 1.5 seconds until full charge**, letting go fires one greatarrow at 95 motion value with 32 recovery ticks. This is half the standard Guild value of 190. The normal coating and projectile paths apply. Precision, full-charge style bonuses and the queued Aerial vault do not apply. Post-launch lateral movement remains available.
* **At full charge**, ordinary release and precision timing are unchanged. A standard draw takes 90 simulation ticks at 30 Hz. Hyper armor still resists eligible reactions from tick 60 through 89 while drawing. Firing ends that protection. Releasing at 1.5 seconds gives up the upcoming protection.

The plant takes 24 ticks. The 21st tick of the pull lands on animation marker 39 for standard weapons, 60 for fast weapons and 63 for landing or counter draws. Each keeps its own full-charge time and final 30 ticks of protection. Arts, exhausted releases and previously queued taps keep their existing behavior.

## Live High Rank retest

One solo Guild hunt per monster used isolated saves, the previous gear and freely moving targets. The automated hunter stopped renewing R on alternate eligible shots and allowed existing gamepad pulses to expire. It did not select emergencies by threat. The audit uses native recovery records and projectile contacts to distinguish actual launches from input requests.

| Target | Emergency hits | Full hits | Hunter Art hits | Net monster HP lost | Outcome |
|---|---:|---:|---:|---:|---|
| Rathian | 3/3 | 2/4 | 1/1 | 311 | Third faint |
| Rajang | 1/4 | 3/3 | 0/0 | 491 | Third faint |
| Glavenus | 3/3 | 1/3 | 0/0 | 112 | Third faint |
| Total | 7/10 | 6/10 | 1/1 | 914 | 0 clears |

All ten emergency requests fired at 95 motion value. Median release time from the first plant sample was 1.765 seconds, including remaining button pulses. The ten ordinary full shots all reached the 195 precision value and launched at a median of 3.078 seconds. The median observed ready pose was 2.984 seconds. Native tests checked the exact tick boundaries.

All 21 plants produced a release with zero sampled root and settled tip drift. The longest sampling gap during a draw was 0.203 seconds. No passive armor reaction was recorded in these hunts. The hunter lost HP within two seconds of one emergency and two full shots. These counts are too small to establish a safety benefit.

Emergency hits coincided with 56–86 HP drops on Rathian, 56 on Rajang and 24 on Glavenus. Full hits included 51–63 on Rathian, 114–153 on Rajang and 40 on Glavenus. One Rajang full hit had two nearby HP changes and was excluded from individual damage readings. Hit location and other sources of damage vary. Total net HP loss includes the whole quest, with 306 HP of recovery on Rathian.

**Recommendation.** Keep the early shot situational. It saved about 1.3 seconds of commitment in these tests, but the Rajang results favor waiting when the opening allows it. The next comparison should trigger early release only when an incoming attack is likely to interrupt the draw, with matched full-draw controls.

## Verification

Two earlier concurrent attempts against Rathian and Rajang ended with a Vulkan device loss after the first faint. Their verified launches remain under `partial` in the [audit data](Greatbow%20emergency%20release.json). All scored hunts ran individually. The archived armor group used two hunts per monster and a different release policy. Its rates are context only.

Native validation at two relocation addresses covered ticks 44 and 45 across six styles, both fast families and the Aerial landing draw, final pre-charge ticks, queued taps, exhaustion, Arts, duplicate protection, lock, armor and lateral recovery. All 24 baseline damage fixtures matched at each address. The paired Feedback module passed its Windows test. These field results cover solo Guild play only.

Build with `--greatbow-balance emergency90` and the paired `GB_GUILD_TRIALS=1` Feedback module. The isolated harness uses `greatbow_emergency90.instrument` on the pinned field recorder. To recheck the archived captures and run the source tests from the Greatbow folder, use the following commands.

```sh
python -B tools/audit_greatbow_emergency90.py <emergency90-folder> "docs/Greatbow draw armor.json" report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```

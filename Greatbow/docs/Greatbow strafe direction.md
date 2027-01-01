# Greatbow strafe direction after a pivot

Six isolated solo Guild hunts against freely moving High Rank Rathian produced 32 releases. The native weapon and player controls stayed unchanged. I shortened the automated hunter's final aiming inputs because they could overlap its first sidestep.

| Test | Releases | Requested travel confirmed | Conflicting stick readings by shot | Other outcomes |
|---|---:|---:|---:|---|
| Hold heading through draw | 9 | 9 | 0 | One left step also had extra displacement |
| Pivot with original inputs | 12 | 9 | 2 | Two early reactions and one 64-unit reversal |
| Pivot with shorter final inputs | 11 | 8 | 0 | Two early reactions and one outside push |

Each pair included one left and one right trial. A confirmation requires at least 40 units in the requested direction, a corresponding stick reading and less than 40 units of opposite movement. A brief wrong input can overlap a confirmed step. The counts in the two middle columns therefore overlap. The measurement ends at recovery tick 20 or the first change out of the firing action. The test excludes rolls, free movement and subsequent knockback.

## Two causes to distinguish

**The original Rathian incident had an outside contribution.** In the [previous comparison](Greatbow%20field%20strafe.md), shot 6 of Rathian B moved 75.57 units opposite a right request by recovery tick 5. Only two strafe steps were possible by then, for a maximum of 32 units. The hunter entered a hit reaction 0.235 seconds after release and lost 22 HP. That trace lacks the raw stick direction, so the exact contribution of the stick remains unknown.

**A separate reversal came from overlapping commands.** On shot 4 of the original right-pivot test, the game received two 10-frame left inputs on launch frame 16553. It received the first right input four frames later. The stick still read left as lateral movement began. The hunter traveled 64 units left before recovering to 112 units right of the starting point. The left-pivot test also had a 16-unit wrong step before a successful strafe.

The revised test hunter caps horizontal aiming pulses at three frames in the final 15 simulation ticks and stops issuing them for the last two ticks. Of 11 releases, ten received a strafe request and nine had an active lateral stick reading during the movement window. All nine agreed with the requested direction. Eight moved cleanly. In the remaining case the hunter had already moved roughly 55 units the wrong way by tick 3, before any strafe step could be applied. The hunter eventually reached 44 units in the requested direction. The two interrupted shots included one reaction already active at the first launch sample and one that began 0.109 seconds after release.

## Scope and verification

- The 90-tick draw, planted movement lock and damage values are unchanged. Across 35 plants, the hunter root and settled tip showed zero sampled drift. Median time to ready in the revised pair was 3.015 seconds.
- Native replay at the original heading (55091) checked both directions at two relocation addresses, variable update sizes, an injected displacement and interruption. All 24 contact fixtures matched the 108-tick control.
- All six hunts ended on the third faint. Missing HUD reference files delayed camp preparation for the revised pair. Both hunters restored full health and stamina before departure. These trials measure direction only. Physical controller feel and the frequency of outside pushes remain open questions.
- The two earlier damage audits reproduced byte for byte. The launch parser now tolerates a single ready-pose sample when the release counter advances between reads, provided the same shot enters firing recovery within 100 ms and three ticks.

## Reproduction

Use `greatbow_direction90.instrument` on the frozen field recorder for the four original direction runs and `greatbow_direction90.handoff` for the two revised pivot runs. For ordinary automated hunts, `field_recorder(folder, source, bounded_pivot=True)` keeps normal direction selection and uses the shorter pulses. Historical captures still use the original recorder.

The [shot records](Greatbow%20strafe%20direction.json) include the prior incident, game stick readings for disputed movement, and controls relative to each affected launch. With the private captures and native validation reports, run the following from the Greatbow directory.

```sh
python -B tools/audit_greatbow_direction90.py <strafe-direction90> <field-strafe90> <diablos-draw108>/draw108/validation.json report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```

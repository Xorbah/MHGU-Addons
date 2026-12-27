# Greatbow planted aim

Nightwatch was tested in two live solo quests with scripted controller inputs, independent disposable hunters and normal monster AI. No target pin, forced knockdown, aim assist or pause was used. These checks cover the draw and launch. They do not measure accuracy, clear times or online replication.

Each row covers one completed shot with the monster in motion. Distances use game coordinates. The boots are measured after the game attaches the weapon, from the first locked pose through release. Tip error is the greatest distance from the lower vertex to the ground contact, measured on those same updates. Mesh samples count a separate read of that vertex during the draw. Monster travel is the maximum displacement from its first sampled position. Launch error compares horizontal greatarrow velocity to release yaw.

| Monster | Pivot | Pose updates | Left / right boot drift | Mesh samples | Max tip error | Monster travel | Launch error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Great Maccao | 35.00° right | 141 | 0 / 0 | 68 | 0.000246 | 2739.4 | 0.000000° |
| Rathian | 35.00° left | 172 | 0 / 0 | 52 | 0.000257 | 1385.9 | 0.000005° |

The game evaluates its animation before attaching the weapon. The game-thread trace reads the ankle and weapon matrices after attachment from the first planted draw update through the first launched projectile. The samples end at launch because the bow lifts normally during recovery. The measurement file lists subsequent recovery readings separately. The independent mesh sampler reads live memory twice, three milliseconds apart. It keeps a pair for measurement when the two boot positions, tip, root, yaw, phase and tick agree. Single reads during assembly can catch temporary poses. The original recording includes the pose trace, the sampled mesh positions, the monster positions and the launch velocity. Interruptions still end a plant normally.

Nightwatch retains the 24-tick plant and 120-tick draw at 30 simulation ticks per second. The stick changes heading at up to 15° per second once the grip is set. The yaw clamp is relative to the initial heading. The grip is recalculated from its initial offset around the stake. The two leg chains use the settled pose through release. The original heading is retained for multiplayer shot identification.

## Repeating a trial

Set `GREATBOW_LAB_ROOT` to a prepared Windows test lab with disposable hunters. In this folder, set `GREATBOW_PAIR_TRIAL` to a fresh name starting with `network-review-`. Run `python pivot_trial.py 1` for Great Maccao or `python pivot_trial.py 2` for Rathian. The script uses a disposable save and writes all samples, including unstable reads and interrupted draws, to the lane's `pivot.jsonl`. The game writes post-attachment poses to `log.txt` on lines starting with `[gb-pose]`. Live attacks can interrupt either scripted attempt. Repeat with another trial name to collect more releases.

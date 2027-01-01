# Greatbow v1.0.0 release checks

## Four-player quest

Four isolated Windows clients used a clean installation of the [published release candidate](https://github.com/Xorbah/MHGU-Addons/releases/tag/greatbow-v1.0.0-rc.1) with its matching feedback module. Each test hunter equipped Last Cataclysm and gunner armor. Controller input drove the hunt. Great Maccao moved freely from Area 5 to Area 8 in Boot to the Head (10106). The hunt tested network behavior, not damage balance.

The host and three guests ran on one PC. Each guest used a separate loopback relay. From departure through hub reunion, the relays added 950 ms of one-way UDP delay and 65 ms of one-way TCP delay, with 950 ms UDP blackouts every 3.1 seconds. All connections stayed open throughout the 325.1-second test interval. The relays dropped 7,039 UDP packets. Measured mean delays by direction ranged from 954.8 to 955.6 ms for UDP and 69.9 to 70.7 ms for TCP.

| Result | Observation |
| --- | --- |
| Launches | 13 total, including two Emergency Releases |
| Remote playback | All 39 observer records appeared once at the owner's power |
| Confirmed hits | All six locations matched across all four clients |
| Monster death | All clients reached zero HP within 0.297 seconds of one another and stayed at zero |
| Completion | No faints. All four showed quest completion, collected rewards, saved and returned to the same four-hunter hub |

Live HP readings agreed in 680 of 835 simultaneous samples. The longest interval with different readings lasted 8.734 seconds while the monster regenerated HP in its sleep and the first wake-up hit arrived. Regeneration differed by up to two HP during that interval before the hit. All four then converged at 413 HP. The last lethal hit and quest outcome agreed. This test used simulated congestion on one machine. It does not cover every internet route or hardware combination.

## Hunter migration

Downloaded the published Windows candidate and its checksum, verified the ZIP and installed into a fresh game directory using the upstream downloads. The public installer archive had SHA-256 `d6f1e6bc84bb5847965431afd59558a71093f68fd917b19f2439dcb1057b10d6`.

The bundled Hunter Import tool correctly refused to copy while the game was open. With all game processes closed it imported two isolated v0.1.1 hunter sets. The first contained the main save and backup. The second also contained the pre-migration save and a linked Definitive Edition equipment file. Both working copies and both Original snapshots matched their entire source sets byte for byte. All 18 synthetic migration checks passed.

Both imported saves reached town in separate automated game launches using the installed game files, imported configuration and save directories. The original sources and snapshots were unchanged after play.

## Release contents

The stable installer creates its own `Greatbow-1.0.0` profile. Import from the active save directory of an earlier profile to continue its hunters. Preserve that earlier profile as a backup. The release carries forward the candidate's gameplay files, including the unchanged v0.9.5 native combat module.

| File | SHA-256 |
| --- | --- |
| Native combat module | `08740a8fc803454c0e41d748f5e4bc13dd5656bcdd36461c6189e01856f1a04d` |
| GreatbowFeedback.dll | `9807f226f438903165d7aafa92b5235166afa5a067271efb17a26ee593e51c2f` |
| Greatbow.patch.gz | `a1087d224f570035e4cfdcee76109b5b69a60c6eb3707747129c010b05a2986a` |

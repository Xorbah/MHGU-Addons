# Greatbow Hunter Art checks

These are individual hits from live MHGURecomp quests against Rathian with Striker and Faultbreaker. The test used scripted controller inputs on separate saves. Each hunter loaded three Arts of the same rank. The gauges started empty and filled through combat. The ordinary hunter save was left alone.

## Controlled shots

Rathian was held at a fixed distance and angle for each shot. The test mode restores most lost HP, so the table uses the game's hit log for arrows and the actual HP change at the instant of the delayed burst. Accuracy, average damage and clear times will differ in normal play.

| Rank | Heavenfall damage | Part power / hit power | Siegebreaker damage by contact | Dragonstake impact + burst |
|---|---:|---:|---|---|
| I | 83 | 666 / 333 | 95 + 95 + 95 + 54 + 54 = **393** | 88 + 80 = **168** |
| II | 95 | 762 / 381 | 70 + 62 + 109 + 109 + 109 = **459** | 98 + 115 = **213** |
| III | 107 | 856 / 428 | 123 + 123 + 70 + 70 + 79 = **465** | 107 + 150 = **257** |

Heavenfall's vertical velocity changed from positive to negative before contact. The part column compares the two attack fields before hit zones and critical rolls. It does not predict the HP needed to break a particular part. In an earlier trial, a shot fell short at 7.3 meters. Aiming from about 6.2 meters worked against a broadside Rathian.

Siegebreaker used the game's Pierce V shot pattern. More of the arrow connects when you aim down the monster's length. The result depends heavily on angle and which parts the arrow crosses. Dragonstake's second hit uses fixed damage and follows the struck monster. The delayed impact uses particles without a persistent arrow model.

## Activation and recovery

All nine activations used the correct slot and played the intended motion. The hunter's sampled position and heading held steady from planting to release. The planted Arts took about 4.8 seconds from Art activation to launch on this equipment. Taking damage can still interrupt the draw and cost the gauge.

Earlier tests showed that one Heavenfall or a full piercing shot could completely refill its own gauge. In the retest, the game's normal hit credit was reversed on the next update. No charge from Art contacts remained after recovery. A close-range hit during planting can still earn charge. Ordinary shots built charge again after the Arts.

## Moving target and limits

In the final three scripted Rank I trials against freely moving Rathian, one Art fired and connected. Siegebreaker hit once for 57 HP. The planting hit had already dealt 13 HP separately. Rathian interrupted Heavenfall about 1.4 seconds after activation and Dragonstake about 2.0 seconds after activation. Neither fired. Earlier development runs also included an interrupted Dragonstake and an incomplete Heavenfall trace. These few attempts show the risk of planting in front of an attacking monster. They are insufficient to estimate an overall hit rate. Try the Arts during a knockdown or another long opening.

The test loaded the Arts through isolated equipment loadouts. The native checks covered the equipment filters, rank values, existing style behaviors and Ironroot compatibility. Navigation through the regular hunter’s menu, audio playback, multiplayer synchronization and long-term balance remain unverified.

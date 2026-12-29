# Testing Circular HUD

From the [project folder](../), run `bash build.sh` and `bash tests/check-build.sh`. The check verifies the x64 DLL format, engine module exports, module list and shader sizes. A native C test also checks hunter nameplate placement, eye and background preservation, and the unchanged layout when the hunter ring is unavailable. On Windows, run `.\Start-HUD.ps1 -CheckOnly` with your game paths configured to verify the pinned installation. These checks do not open the game.

## Earlier gameplay checks

The following observations come from the standalone Minegarde 0.22.2 development build. The recordings, profiles and raw logs remain private.

- **Two hunters.** The monster owner displayed five guest damage reports totaling 74 damage. Six additional simulated contacts produced no duplicate numbers. A Crag S Lv1 shot showed 4 on impact and 32 on detonation about 1.8 seconds later. Both screens showed matching status buildup and decay.
- **Solo ammunition.** In a controlled Light Bowgun test, 168 displayed damage matched the change from 2,205 to 2,037 HP. The test covered Crag, Poison, Para, Pierce, Clust and Sleep. A Sleep round increased the meter with no damage number.
- **Status layout.** A separate staged test populated all nine counters. Natural activation of every status has yet to be verified.
- **Textures.** Switching during a hunt worked through F6 and the Forge menu. Two local tests on a GTX 1080 at 1280 × 720 exercised cache population and release. Performance on other hardware can differ.

## What to check in a new build

1. Start in Standard mode. Check the health and stamina rings, weapon icon and alert eye in a hunt. Expand the item column and verify its selection against the equipped item.
2. Use a companion and a second hunter. Verify each hunter has one weapon symbol inside their ring, with their name aligned to the left of the plate. Check both alert eyes, the companion face and the health change on each screen.
3. Compare ranged impacts, delayed explosions and non-damaging status hits. Compare accepted owner reports separately from guest predictions. Reports without an aggro callback may be combined or missing.
4. Toggle HD and return to Standard. Restart once to check preference persistence.

Three- and four-hunter combat, online joins and disconnects, HDR and every weapon gauge remain unverified. The Connected Fields synchronization and post-defeat checks belong to its own combat module.

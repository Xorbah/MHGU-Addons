# Greatbow draw and Brace feedback

Use the same updated module on all four hunters. The [four-hunter flight test](Multiplayer%20flight.md) verified matching Greatarrow hit positions under congestion. The [mixed-frame-rate test](Multiplayer%20height.md) checks the revised flight arc and all four impact positions. Network delay can still shift playback timing.

This module requires a compatible Greatbow installation. The meter appears above the hunter during a plant. It disappears after release or interruption. A Perfect Brace flash can finish during recoil.

| Display | Meaning |
| --- | --- |
| Plant / Draw | The greatarrow advances as the actual combat cycle progresses. |
| Brass notch (v0.9.5) | Marks 1.5 seconds into the draw. Its position changes with draw speed. |
| Early (v0.9.5) | Release R now to fire an Emergency Release. Keep holding for full power. |
| Jade chevrons (v0.9.5) | Passive draw armor is active. You still take damage. The shield on the right tracks Brace independently. |
| Queued | You released R early. The shot will fire when the draw finishes if the hunter stays planted. |
| Full | The gold diamond marks full charge. |
| Overdraw | The striped orange arrow appears 24 simulation ticks after full charge. |
| Strain | At 60 ticks of holding, the warning turns red. |
| Brace / Tired | An empty shield means B is available. Tired means stamina is below the cost. |
| Armed | The blue shield means Brace is active. |
| Wind | Only the remaining roar and wind protection applies during the draw. |
| Perfect | The jade pulse and two-note chime confirm the perfect block. One short follow-up guard is available until spent or expired. |
| Used | A crossed shield means this plant has no Brace left. |

In the revised v0.2.0 development build, Armed lasts two seconds. Perfect also shortens recovery on the resulting ordinary shot, even if the second block is spent. A fresh R press in the final 0.4 seconds of recovery queues the next plant. The meter's Queued label refers to releasing the current arrow early.

The extra chime uses Windows playback on the default output at the game's startup volume. Live changes of audio device or volume in the game aren't mirrored by this additional sound. The normal combat sounds remain in the game mix.

## Planted aim

Choose the initial facing as you plant. Once the lower tip touches down, tilt the left stick sideways to turn the bow. Full stick travels 15° per second and stops at 35° to either side of the planting direction. A light tilt makes a smaller correction. Center the stick to keep the new heading. A target outside the arc requires a new plant. There is no automatic tracking.

In v1.0.0-rc.1, Nightwatch takes three seconds from initial plant to full draw. Releasing R before 1.5 seconds queues a full shot. After that point the EARLY prompt indicates Emergency Release is available. Turning does not spend Brace, reset charge or allow walking. Steering ends when the release starts. Hit reactions and normal recovery still take precedence.

See [the field measurements](Planted%20aim.md) for the live checks and how to repeat them.

## Multiplayer

Use the same module on every client. See the [pivot test](Multiplayer%20pivot.md) for measurements under congestion and the [build instructions](../README.md) for offline tests.

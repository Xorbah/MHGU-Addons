# Greatbow forge guide

The v1.0.0-rc.1 build uses Glavenus Tailpiece ×1 to forge Cinderedge and Glavenus Tailedge ×1 for Lv 2. The published v0.1.1 build still needs Tailedge ×1 at the forge and Tailpiece ×2 at Lv 2. See the [complete price and recipe list](Greatbow%20progression%20matrix.md) for this build.

Launch the Greatbow profile and choose **Forge Weapons → Greatbow** at the smithy. There are 29 forge entries. Vespersting has two direct upgrades followed by a named final form. Chitinweave has a separate branching tree. The starter Petrified Greatbow uses the base Bow recipe.

## Attack progression

The Petrified line has 50, 66 and 84 attack at Lv 1, 2 and 3. Adamant Spine has 140 attack. These are equipment stats. Taking a stronger Greatbow into a lower-rank quest keeps its full attack. Quest defenses and the part you hit still affect damage.

[Rank comparisons and changes](Greatbow%20rank%20balance.md)

## Firing a Greatbow

Point the left stick where you want to fire as you press R. Push the stick all the way to set your camera-relative heading directly. For a small correction within 45 degrees of your current facing, tilt it about halfway as you press R. This adjusts your heading once before the tip plants. Center the stick to keep your facing. The standard three-second draw includes the 0.8-second plant. Your position stays locked through release. With Greatbow Feedback installed, use the left stick to pivot up to 35 degrees either way at 15 degrees per second. Center the stick to hold the angle. A monster can still interrupt you. Releasing before 1.5 seconds queues a full shot. Once EARLY appears, releasing R fires an Emergency Release. Jade chevrons indicate passive armor during the final second. Damage still applies. Hold left or right after firing to strafe. Holding through the draw gives you control over the timing.

| When you release | Guild motion value on a standard bow |
|---|---:|
| Release before 1.5 seconds, queued until ready | 190 |
| Emergency Release | 95 |
| First 7 ticks after the cue, about 0.23 seconds | 195 |
| After precision ends and before the second cue | 190 |
| Second cue at 0.8 seconds through 2 seconds | 200 |
| More than 2 seconds past full draw | Falls toward 132 |
| 3 seconds past full draw or stamina depleted | Forced shot at 132 |

The timer starts at full draw. Empty stamina cannot skip the plant or draw. Runner reduces stamina use. The maximum hold time still applies. An exhausted shot loses timed bonuses, uses standard recovery and cannot automatically trigger an Aerial vault.

Adept keeps its stronger precision shot. Gilt Razor and its evolution use their own precision bonus. Other styles gain 10 motion value for overdraw unless a weapon already grants a special overdraw bonus. Guild retains its larger bonus. Early release is still how Striker gets a faster recovery and Aerial queues a vault.

Raw power before critical hits and hit zones is effective attack multiplied by motion value and 1.25, divided by 100, rounded to the nearest whole number. Piercing arrows split this over three expected contacts. Actual contacts depend on the monster and shot angle. Affinity, elemental damage and coatings are separate. Treat previous field comparisons as historical results for the build they tested.

[Combat checks and measured results](Greatbow%20combat%20checks.md)

## Greatbow Hunter Arts

Equip a Greatbow, then select Hunter Arts at the Item Box. The Greatbow has three offensive Arts in addition to Ironroot Stance. Your equipped Greatbow determines the highest rank you can use. Higher ranks take more gauge. Choose one rank per Art, subject to your style's slot limit. Ironroot Stance is available on every Greatbow.

| Equipped Greatbow | Available ranks |
|---|---|
| Freshly forged Lv 1, including Chitinweave | I |
| Lv 2 or Razorweave | I and II |
| Lv 3, any named final evolution, Bastionwing, Voltwing or Queen's Aegis | I, II and III |

The game displays named evolutions as Lv 1. They keep access to Rank III. Razorweave is the intermediate insect upgrade and gives Rank II. Vespersting follows the standard level progression through Lv 3, and Gilded Sting keeps all three ranks. Switching to a lower-level bow can leave slots empty. The game clears an ineligible Art on quest load. Choose a supported rank at the Item Box before departing. No permanent unlock flags are added to the save.

Draw the weapon and line up the shot first. Once an Art is full, use its normal Hunter Art input while standing on the ground. The Art plants automatically, locks your position and facing, and fires at full draw. On the tested Striker layout, D-pad Up uses slot 1, Right uses slot 2 and Down uses slot 3. Leave enough stamina for the entire pull. A hit can still interrupt the shot. The Art spends its own gauge when you start. Use regular attacks to recharge. The offensive Art hits themselves earn no charge.

| Art | Gauge I / II / III | How to use it |
|---|---|---|
| Heavenfall | 550 / 675 / 800 | Give the arrow room to climb. Try about 6 meters from a broadside Rathian. The rising arrow turns down into a heavy impact. It has 245 / 280 / 315 motion value and double part damage. |
| Siegebreaker | 600 / 725 / 850 | Shoot down the length of a monster for multiple piercing contacts. The first hit has 100 / 115 / 130 motion value. Each later hit has 50 / 60 / 70. Coating buildup is limited to one application per arrow. |
| Dragonstake | 500 / 625 / 750 | The initial hit has 145 / 160 / 175 motion value. The barb stays on the monster for 1.5 seconds, then bursts for 80 / 115 / 150 fixed damage. |
| Ironroot Stance | 500 | Gain 15 seconds of defense and resist wind and ordinary knockback during a planted draw. Dashing is unavailable during the stance. |

[Progression and damage tests](Greatbow%20Art%20progression.md) | [Earlier Hunter Art tests](Greatbow%20Hunter%20Art%20checks.md)

## Hunter Styles

All six styles keep your feet and the bow tip planted. You can still pivot up to 35 degrees to either side. A normal opening takes 0.8 seconds to plant and 4 seconds to draw. An earned fast shot still needs a grounded plant, then draws in 1.33 seconds. Tap **A alone** for the style inputs below. **X+A** still manages coatings and **B** still braces during the draw.

| Style | How to use it | What you earn |
|---|---|---|
| Guild | Hold through the second cue. Tap A between 0.8 and 2 seconds past full draw. | **Steady Draw** holds peak overdraw power past 2 seconds. Release before 3 seconds. Exhaustion and the time limit still force a weak shot. |
| Striker | Land a greatarrow. Tap A just after the arrow leaves the bow to bash a nearby target. | **Recoil Bash** hits for 40 motion value. The arrow adds 30 charge to each equipped Art, capped at full and credited once per projectile. Queue an early release for the usual short recovery. |
| Aerial | Release early to queue a vault, or time the shot manually and tap A just after launch. Make contact with a monster, steer on landing and plant within 1.5 seconds. | **Vault Strike** uses the jumping melee attack on contact. A successful rebound keeps its brief armor and earns a fast 200-motion-value follow-up. A missed vault earns neither. |
| Adept | Trigger a perfect evade against an incoming attack. Start the next plant within 4 seconds of the evade. | **Countershot** draws quickly and adds 15 motion value through the first 2 seconds of full draw. A precision counter reaches 210 on a standard bow. An ordinary roll gives no bonus. |
| Valor | Tap A during the pull to spend 15 stamina. Land that shot, then plant again within 3 seconds of impact. | **Valor Stance** earns one fast follow-up with 15 extra motion value through 2 seconds of full draw. It cannot prime itself. Active Valor still improves damage and recovery. |
| Alchemy | Hold at full draw for at least half a second and fire to brew one temporary **Vigor Coating**. Tap A during the next pull to apply it. | The support arrow restores up to 25 stamina to the shooter and nearby living hunters in the same area on first contact. It stacks with the pouch coating. A miss spends the brew, an interrupted draw keeps it, and a support shot cannot brew another. |

A charge sound confirms Steady Draw, Valor Stance and Vigor Coating. Counter and stance follow-ups are spent when you plant. A hit reaction can interrupt the sequence. Recoil Bash and the manual vault use the first part of shot recovery, so press A as the arrow leaves.

[Hunter Style test results](Greatbow%20style%20checks.md)

## Greatarrow coatings

The standard greatarrow needs no ammunition. To use a coating, bring the item in your pouch, select it, then press **X+A with the weapon out**. A coated release spends one unit, including a miss. The last unit still applies to that arrow. The next shot is plain unless you load another coating.

| Coating | Standard effect | Specialist effect |
|---|---|---|
| Power Lv1 | +12% to pre-critical raw, rounded per contact | Same on all Greatbows |
| Element Lv1 | Uses the game's elemental boost on bows with a built-in element | Stormhowl Lv 3 went from 43 to 55 Thunder in the test loadout |
| C.Range | Within 6 m horizontally of the plant, the part damage value increases by 35% | Same on all Greatbows |
| Poison | 40 on a successful roll, with a 90% base chance | Thornshriek and Venom Anthem apply 50 on success. Queenspine always applies 40. Alchemy's extended hold guarantees the roll. |
| Paralysis | 32 | 40 on Stormhowl, Fanglock, Cutpurse and Vespersting lines, including Gilded Sting |
| Sleep | 25 | 35 on Nightwatch, Dreamwarden and Catnap |
| Exhaust | At least 8 on qualifying hits | At least 12 on Emberbill, Sunburst Beak, Breakwater and Queen's Aegis. KO is separate. |
| Blast | 24 | 32 on Cinderedge, Caldera Edge and Slagknuckle |

These are the arrow's values before monster resistance, decay and any active status. Piercing greatarrows have one chance to apply status per arrow. Subsequent contacts keep their physical damage. A nearby Ground Stake can add a separate small amount of buildup.

For paralysis, line up a second shot as soon as you have another safe opening. Long gaps let the meter drain. Use C.Range for a close shot at a part you want to break. Its bonus applies to the secondary damage value, so a larger HP loss is not guaranteed. The number of arrows needed to break a part still needs testing.

[Coating tests and field results](Greatbow%20coating%20checks.md)

## Close combat and defense

With the Greatbow unsheathed and your feet on the ground, use the first melee swing to bash or thrust. Let the stick return to neutral for a bash. The normal A follow-up and X+A coating command are unchanged.

| Move | Input | What it does |
|---|---|---|
| Bow Bash | A with the stick centered | Strike with the bow arm. This short blunt hit deals 22 motion value and carries 18 KO and 12 exhaust. Aim for the head to build stun. |
| Greatarrow Thrust | Stick + A | Drive the greatarrow forward for a longer cutting hit with 32 motion value. |
| Ground Stake | Start a grounded draw | The tip strikes once as the plant finishes, about 0.8 seconds in. It deals 12 motion value at your feet. You have to finish planting for the hit to come out. |
| Defensive Brace | Tap B during the plant, draw or full hold | Spend 20 stamina once per draw to resist one reaction. In the revised v0.2.0 build, the guard lasts 2 seconds for an ordinary stagger, roar or wind pressure (1.5 seconds in v0.1.1). If unused, protection against roars and wind lasts through the rest of the pull. Holding at full draw adds no extra time. You still take damage. Pins, status effects and major knockdowns can interrupt you. |
| Perfect Brace | Tap B less than 0.25 seconds before a stagger, roar or gust | The first block refunds up to 10 stamina and kicks up dirt at the planted bow. For the next 0.6 seconds, you can shrug off one more ordinary stagger or gust. This extra block cannot stop another roar or earn another refund. In the revised v0.2.0 build the shot also recovers up to 0.27 seconds sooner. |
| Replant (revised v0.2.0) | Tap R again during the final 0.4 seconds of shot recovery | Your next plant starts as soon as recovery ends. Hold R if you want to time the next release yourself. A melee follow-up, recoil step, vault or interruption takes priority. This requires an ordinary, non-exhausted shot. |
| Recoil Step | Tap B just after the arrow leaves | Spend the usual backstep stamina to retreat while recovering. Press within the first 0.6 seconds of recovery. You can step as early as 0.1 seconds after launch. The first valid A or B command you queue wins. A queued Aerial vault takes priority. |

**From a shot into melee.** Tap A within the first 0.6 seconds after launch. Center the stick for Bow Bash or point it for Greatarrow Thrust. Striker keeps Recoil Bash and Aerial keeps its vault. X+A still handles coatings.

**From melee back into a draw.** Tap R as Bow Bash or Greatarrow Thrust finishes. The game remembers the press for up to 0.75 seconds and plants as soon as the swing allows a follow-up. The full plant and draw still apply. A knockback, roll or sheath cancels the queued draw. Keep R held to choose release timing.

**Stamina.** A successful launch restores up to 10 stamina during follow-through, even on a miss. Exhausted shots and interrupted draws give none. You need 20 stamina to start a Brace. Perfect timing returns 10 immediately, separately from the shot recovery. Damage, pins, status effects and major knockdowns remain threats.

**Listen for the shot.** The stake, midpoint of the pull and release have separate sound cues. Hold at full draw to hear the charge cues. Perfect Brace adds a burst of dirt at the bow tip. A piercing arrow plays its impact cue on its first contact.

**Perfect recovery.** A standard Guild shot recovers in 0.80 seconds after a Perfect Brace, down from 1.07 seconds. Spending the second block keeps that benefit. Faster recoveries have a 0.40-second minimum. The bonus and the replant buffer exclude Hunter Arts and exhausted releases. Each replant still requires the normal planted draw unless you separately earned a style or weapon bonus.

**Timing tip.** Brace early for a reliable response to a roar, or wait until just before it hits for Perfect Brace. Tap B once. Pressing it again during the same draw cannot refresh either window. Damage still applies on both blocks.

Brace never releases the string or lets you move. To step back after a brace, release B and tap it again after the shot. If the monster knocks you out of the draw, the normal hit reaction takes over.

[Live hunt results and test limits](Greatbow%20moveset%20checks.md)

## Vespersting · Altaroth, Bnahabra and Seltas

Seltas carapace braces the limbs. Bnahabra wings form the paired vanes and Altaroth jaws hold the amber reservoir at the grip. Forge it in High Rank for **11,700z**, then use **Upgrade Equipment** for Lv 2 (15,600z) and Lv 3 (23,400z). Reaching Lv 3 costs **50,700z** in total.

Vespersting Lv 1 through Lv 3 have **20% affinity**, Water damage and boosted Paralysis Coating. Equip the coating to build paralysis. The arrow flies 25% faster than a standard greatarrow and hits once. The standard 0.8-second plant and 4-second draw remain in place, with the hunter locked through release. The usual style-specific abilities still apply.

| Tier | Raw | Water | Altaroth | Seltas | Bnahabra |
|---|---:|---:|---|---|---|
| Lv 1 | 86 | 14 | Altaroth Jaw ×3 | Seltas Carapace ×3 | Bnahabra Wing ×4 |
| Lv 2 | 106 | 21 | Quality Stomach ×3 | Seltas Horn+ ×2 | Bnahabra Carapace ×4 |
| Lv 3 | 135 | 30 | Premium Stomach ×3 | Seltas Hardhorn ×2 | Bnahabra Razorwing ×5 |

For Lv 3, break the horn on a G Rank [Seltas](https://mhgu.kiranico.com/monster/6d786) and carve G Rank [Altaroth](https://mhgu.kiranico.com/monster/68b46) and [Bnahabra](https://mhgu.kiranico.com/monster/60a36).

### Gilded Sting · Ahtal-Ka

**Vespersting Lv 1 → Lv 2 → Lv 3 → Gilded Sting**. Both level increases use Altaroth, Bnahabra and Seltas materials. At Lv 3, select the weapon under **Upgrade Equipment** and choose **Gilded Sting**. Existing Lv 3 copies qualify.

| Final form | Raw | Affinity | Water | Upgrade | Materials |
|---|---:|---:|---:|---:|---|
| Gilded Sting | 160 | +25% | 38 | 58,000z | Ahtal-Ka Foreblade ×2, Ahtal-Ka Gold Cocoon ×4, Ahtal-Ka Fine Silk ×3 |

Break [Ahtal-Ka’s claws](https://mhgu.kiranico.com/monster/6eaad) for the blades. The final form keeps the fast, single-hit arrow and boosted Paralysis Coating. The full line costs **108,700z**.

## Six more Greatbows

Use **Forge Weapons → Greatbow** for the first tier, then **Upgrade Equipment** for both direct upgrades. The recipes appear as you obtain their key materials. These six lines currently end at Lv 3. All retain the movement lock from planting through release.

Felynes and Melynx drop Pawprint Stamps in Low and High Rank and Pawprint Tickets in G Rank. Melynx also drop Barrel Lids in G Rank. See the [Felyne drops](https://mhgu.kiranico.com/monster/643d6) and [Melynx drops](https://mhgu.kiranico.com/monster/6e3b6).

### Queenspine · Rathian

Poison-coated hits bypass the usual 10% failed buildup roll. Each qualifying hit supplies 40 buildup before monster resistance. An uncoated shot still deals fire damage.

Affinity stays at 15%. The base forge costs 10,200z.

| Tier | Raw | Element | Materials |
|---|---:|---|---|
| Lv 1 | 74 | Fire 15 | Rathian Spike ×2, Rathian Shell ×4, Rathian Webbing ×3 |
| Lv 2 | 97 | Fire 24 | Rathian Spike+ ×3, Rathian Carapace ×4, Rathian Scale+ ×6 |
| Lv 3 | 155 | Fire 34 | Rathian Surspike ×2, Rathian Weave ×4, Rathian Ruby ×1 |

### Slagknuckle · Brachydios

Boosts Blast Coating. Hold for at least 0.8 seconds past full draw to add 20 motion value to the shot. The bonus stacks with the Guild hold bonus.

Affinity stays at 0%. The base forge costs 17,700z.

| Tier | Raw | Element | Materials |
|---|---:|---|---|
| Lv 1 | 96 | — | Brach Pounder ×2, Brach Ebonshell ×3, Mystery Slime ×4 |
| Lv 2 | 118 | — | Brach Pounder+ ×2, Brach Ebonshell+ ×4, Glowing Slime ×4 |
| Lv 3 | 170 | — | Brach Obliterator ×2, Fine Brach Ebonshell ×4, Brach Gem ×1 |

### Shearwake · Ceanataur

Pierces along the shot line. Recovery takes at most 0.8 seconds. Each contact receives one third of the normal shot budget, so shoot lengthwise.

Affinity stays at 35%. The base forge costs 10,650z.

| Tier | Raw | Element | Materials |
|---|---:|---|---|
| Lv 1 | 85 | — | Ceanataur Claw ×2, Ceanataur Leg ×4, Ceanataur Shell ×4 |
| Lv 2 | 108 | — | Ceanataur Claw+ ×3, Ceanataur Leg+ ×4, Ceanataur Carapace ×5 |
| Lv 3 | 148 | — | Ceanataur Hardclaw ×3, Heavy Ceanataur Leg ×5, Ceanataur Cortex ×6 |

### Breakwater · Hermitaur

Adds 10, 20 and 30 defense as the shell thickens. Exhaust Coating applies at least 12 stamina damage on qualifying hits. Carries water damage.

Affinity stays at 0%. The base forge costs 8,850z.

| Tier | Raw | Element | Materials |
|---|---:|---|---|
| Lv 1 | 81 | Water 16 | Hermitaur Claw ×2, Hermitaur Shell ×4, Black Pearl ×1 |
| Lv 2 | 105 | Water 26 | Hermitaur Claw+ ×3, Hermitaur Carapace ×5, Black Pearl ×3 |
| Lv 3 | 162 | Water 37 | Hermitaur Hardclaw ×2, Hermitaur Cortex ×5, Fine Black Pearl ×2 |

### Catnap · Felyne

Boosts Sleep Coating. The planted draw takes 3.2 seconds after the 0.8-second plant. Aerial follow-ups still use the faster landing draw.

Affinity stays at 15%. The base forge costs 4,800z.

| Tier | Raw | Element | Materials |
|---|---:|---|---|
| Lv 1 | 58 | — | Pawprint Stamp ×1, Giant Acorn ×2, Sleep Herb ×6 |
| Lv 2 | 79 | — | Pawprint Stamp ×3, Coma Sac ×2, High-quality Pelt ×4 |
| Lv 3 | 141 | — | Pawprint Ticket ×2, Torpor Sac ×3, Prized Pelt ×3 |

### Cutpurse · Melynx

Boosts Paralysis Coating. Recovery takes at most two thirds of a second. Shorter style recoveries still apply.

Affinity stays at 40%. The base forge costs 5,850z.

| Tier | Raw | Element | Materials |
|---|---:|---|---|
| Lv 1 | 61 | — | Pawprint Stamp ×2, Felvine ×5, Parashroom ×4 |
| Lv 2 | 84 | — | Pawprint Stamp ×3, Omniplegia Sac ×2, Spiky Acorn ×3 |
| Lv 3 | 147 | — | Pawprint Ticket ×2, Barrel Lid ×2, Ultraplegia Sac ×3 |

## Earlier first-shot checks against Rathian

These historical hits predate the rank balance update. Use the upgrade tables for current attack values.

Each new Lv 1 Greatbow was equipped on a separate test hunter copy. The same automated Guild opener fired one uncoated arrow at a freely moving Rathian from 21 m. Each result is a single observation. The shots did not test coatings or manual hold bonuses.

| Greatbow | Contacts | HP removed |
|---|---:|---:|
| Queenspine | 1 | 87 |
| Slagknuckle | 1 | 111 |
| Shearwake | 5 | 141 |
| Breakwater | 1 | 97 |
| Catnap | 1 | 44 |
| Cutpurse | 1 | 73 |

[21 final forms compared](Greatbow%20field%20comparison.md)

## Original lines at Lv 2

Choose **Upgrade Equipment** and select an existing Greatbow. The following 21 bows can advance to Lv 2 and Lv 3 before taking a named final form. Their affinity, shot pattern, coatings and special effects carry through all stages. The model changes on the final upgrade. Every line uses the hunter’s effective attack, including bonuses from equipment and the item pouch. The insect tree below keeps its named branches.

| Greatbow | Raw | Element | Lv 2 cost | Lv 2 materials |
|---|---:|---|---:|---|
| Petrified Greatbow | 50 → 66 | — | 1,700z | Machalite Ore ×3, Earth Crystal ×4, Iron Ore ×6 |
| Hornstake | 108 → 131 | — | 30,000z | Diablos Hardhorn ×1, Diablos Cortex ×3, Diablos Fang ×5 |
| Nightwatch | 62 → 80 | — | 8,400z | Malfestio Wingtalon+ ×3, Malfestio Wing ×2, Coma Sac ×2 |
| Nightspike | 64 → 83 | — | 10,800z | Narga Razor ×2, Nargacuga Pelt+ ×4, Nargacuga Marrow ×1 |
| Frosttusk | 78 → 101 | Ice 16 → 24 | 24,000z | Amber Hardfang ×2, Barioth Cortex ×4, Cryo Sac ×2 |
| Cinderedge | 91 → 118 | Fire 24 → 32 | 37,000z | Glavenus Tailedge ×1, Glavenus Hellshell ×4, Molten Bursa ×2 |
| Stormhowl | 86 → 112 | Thunder 26 → 36 | 35,000z | Zinogre D-Shocker ×3, Zinogre Hardhorn ×2, Zinogre Electrofur+ ×4 |
| Dreadhorn | 160 → 179 | — | 76,000z | Diablos Hardhorn ×3, Blos Medulla ×2, Diablos Cortex ×6 |
| Silktide | 78 → 97 | Water 22 → 31 | 33,000z | Mizutsune Silkfin ×3, Mizutsune Purplefell ×4, Distilled Bubblefoam ×3 |
| Eclipse | 87 → 105 | Dragon 20 → 28 | 43,000z | Gore Magala Sensor ×2, Gore Magala Eclipse ×3, Gore Magala Mantle ×1 |
| Comet Lance | 108 → 126 | — | 88,000z | Ruby Dragon Mindstone ×1, Valstrax Lancewing+ ×4, Shimmering Dragonfluid ×4 |
| Black Ruin | 149 → 166 | Dragon 42 → 48 | 130,000z | Fatalis Evil Eye ×2, Fatalis Cortex ×5, Fatalis Hardhorn ×3 |
| Kingspyre | 96 → 122 | Fire 32 → 40 | 41,000z | Rathalos Fellwing ×3, Rathalos Cortex ×4, Rathalos Mantle ×1 |
| Gilt Razor | 100 → 121 | — | 47,000z | Seregios Airblade+ ×3, Seregios Impaler+ ×2, Seregios Slavescale+ ×5 |
| Siegefall | 136 → 150 | Dragon 18 → 24 | 96,000z | Lao-Shan Mantle ×1, Lao-Shan Megaclaw ×4, Lao-Shan Cortex ×6 |
| Emberbill | 60 → 81 | Fire 14 → 21 | 5,200z | Kut-Ku Auricle ×2, Kut-Ku Carapace ×4, Inferno Sac ×2 |
| Thornshriek | 83 → 105 | Fire 18 → 26 | 27,000z | Rejuvenated Beak ×1, Garuga Fellwing ×3, Garuga Lash ×2 |
| Blue Streak | 63 → 85 | — | 3,600z | Velocidrome Claw+ ×4, Velocidrome Hide+ ×3, Velociprey Scale+ ×5 |
| Fanglock | 65 → 87 | — | 5,600z | Gendrome Fang+ ×4, Gendrome Hide+ ×3, Omniplegia Sac ×2 |
| Skyneedle | 82 → 101 | Thunder 40 → 48 | 53,000z | Kirin Azure Peak ×2, Platinum Mane ×3, Kirin Thunderlash ×2 |
| Abyssal Coil | 94 → 115 | Thunder 22 → 32 | 39,000z | Deathly Shocker ×3, Lagia Hardhorn ×2, Lagiacrus Shard ×5 |

The smithy charged 1,700z for Petrified Greatbow and 41,000z for Kingspyre. The full set of upgrades matched the expected total in the v0.2.0 test.

## Lv 3 and final forms

Use **Upgrade Equipment** twice on a Lv 2 Greatbow. Lv 3 keeps the existing model. The next upgrade converts it into the named weapon shown below. Each final form displays Lv 1, has its own model and cannot be forged separately. These upgrades consume the current weapon and the listed parts.

Each upgrade changes the attack stat used to calculate greatarrow power. There is no extra rank multiplier. Elemental power is listed separately.

| Greatbow | Lv 3 stats | Lv 3 materials | Final form | Final stats | Final materials |
|---|---|---|---|---|---|
| Petrified Greatbow | 84 raw | Carbalite Ore ×3, Dragonite Ore ×4, Novacrystal ×2 | **Adamant Spine** | 140 raw | Purecrystal ×1, Dragonbone Artifact ×2, Meldspar Ore ×3 |
| Hornstake | 150 raw | Diablos Chine ×3, Diablos Hardhorn ×4, Diablos Tailcase+ ×2 | **Faultbreaker** | 174 raw | Lrg Wyvern Gem ×1, Hyper Diablos Cortex ×2, Diablos Hardhorn ×3 |
| Nightwatch | 115 raw | Malfestio Grandwing ×3, Malfestio Hrd Wingtalon ×4, Torpor Sac ×2 | **Dreamwarden** | 140 raw | Fey Wyvern Gem ×1, Hyper Azurefeather+ ×2, Malfestio Tailblade ×3 |
| Nightspike | 106 raw | Nargacuga Cutwing+ ×3, Narga Tailspear ×4, Nargacuga Blackfur+ ×2 | **Moonless Fang** | 145 raw | Nargacuga Mantle ×1, Hyper Narga Shard ×2, Nargacuga Cutwing+ ×3 |
| Frosttusk | 126 raw, 30 Ice | Barioth Thickfur ×3, Barioth Talon ×4, Amber Hardfang ×2 | **Glacial Tusk** | 151 raw, 38 Ice | Lrg Wyvern Gem ×1, Hyper Barioth Piel ×2, Amber Hardfang ×3 |
| Cinderedge | 147 raw, 38 Fire | Glavenus Hellshell ×3, Glavenus Hardfang ×4, Glavenus Tailpiece ×2 | **Caldera Edge** | 170 raw, 46 Fire | Glavenus Pallium ×1, Hyper Glavenus Scale X ×2, Molten Bursa ×3 |
| Stormhowl | 139 raw, 43 Thunder | Zinogre Hardclaw ×3, Zinogre D-Shocker ×4, Zinogre Hardhorn ×2 | **Tempest Howl** | 161 raw, 52 Thunder | Zinogre Skymerald ×1, Zinogre D-Shocker ×2, Zinogre Lash ×3 |
| Dreadhorn | 196 raw | Hyper Diablos Cortex ×3, Diablos Chine ×4, Diablos Hardhorn ×2 | **Worldsplitter** | 214 raw | Lrg Wyvern Gem ×1, Blos Medulla ×2, Diablos Hardhorn ×3 |
| Silktide | 121 raw, 38 Water | Mizutsune Hardclaw ×3, Mizutsune Purplefell ×4, Mizutsune Silkfin ×2 | **Pearlcurrent** | 141 raw, 46 Water | Mizutsune Pallium ×1, Mizutsune Silkfin ×2, Distilled Bubblefoam ×3 |
| Eclipse | 130 raw, 34 Dragon | Gore Magala Eclipse ×3, Gore Magala Sensor ×4, Gore Magala Lash ×2 | **Umbral Eclipse** | 151 raw, 42 Dragon | Gore Magala Mantle ×1, Gore Magala Sensor ×2, Gore Magala Eclipse ×3 |
| Comet Lance | 143 raw | Valstrax Lancewing+ ×3, Valstrax Spineshell+ ×4, Valstrax Helixtail ×2 | **Starfall Lance** | 161 raw | Ruby Dragon Mindstone ×1, Valstrax Lancewing+ ×2, Shimmering Dragonfluid ×3 |
| Black Ruin | 184 raw, 54 Dragon | Fatalis Fellwing ×3, Fatalis Hardhorn ×4, Fatalis Evil Eye ×1 | **Last Cataclysm** | 202 raw, 62 Dragon | Fatalis Devileye+ ×1, Fatalis Evil Eye ×1, Fatalis Fellwing ×3 |
| Kingspyre | 145 raw, 46 Fire | Rathalos Fellwing ×3, Rathalos Cortex ×4, Rathalos Lash ×2 | **Crownfire** | 168 raw, 54 Fire | Rathalos Mantle ×1, Rathalos Fellwing ×1, Rathalos Ruby ×1 |
| Gilt Razor | 142 raw | Seregios Airblade+ ×3, Seregios Carver+ ×4, Seregios Breacher+ ×2 | **Gilded Tempest** | 163 raw | Seregios Lens ×1, Seregios Airblade+ ×2, Seregios Impaler+ ×3 |
| Siegefall | 166 raw, 30 Dragon | Lao-Shan Megaclaw ×3, Lao-Shan Cortex ×4, Lao-Shan Hardhorn ×1 | **Citadel's End** | 183 raw, 37 Dragon | Lao-Shan Mantle ×1, Lao-Shan Hardhorn ×2, Lao-Shan Cortex ×3 |
| Emberbill | 117 raw, 28 Fire | Kut-Ku Cortex ×3, Kut-Ku Weave ×4, Conflagrant Sac ×2 | **Sunburst Beak** | 149 raw, 36 Fire | Kut-Ku Luckear ×1, Hyper Kut-Ku Shard ×2, Splendid Beak ×3 |
| Thornshriek | 130 raw, 32 Fire | Garuga Fellwing ×3, Garuga Cortex ×4, Garuga Lash ×2 | **Venom Anthem** | 152 raw, 40 Fire | Fey Wyvern Gem ×1, Garuga Silverpelt ×2, Rejuvenated Beak ×3 |
| Blue Streak | 119 raw | Velocidrome Piel ×3, Velociprey Shard ×4, Velocidrome Talon ×2 | **Cobalt Rush** | 148 raw | Fey Wyvern Gem ×1, Velocidrome Head ×1, Velocidrome Talon ×3 |
| Fanglock | 121 raw | Gendrome Piel ×3, Genprey Shard ×4, Gendrome Hardfang ×2 | **Nervebinder** | 152 raw | Fey Wyvern Gem ×1, Gendrome Head ×1, Ultraplegia Sac ×3 |
| Skyneedle | 121 raw, 54 Thunder | Kirin Finehide ×3, Platinum Mane ×4, Kirin Azure Peak ×2 | **Heavenpiercer** | 146 raw, 62 Thunder | Lrg Elder Dragon Gem ×1, Kirin Azure Peak ×2, Kirin Thunderlash ×3 |
| Abyssal Coil | 137 raw, 39 Thunder | Deathly Shocker ×3, Lagia Hardhorn ×4, Lagiacrus Flail ×2 | **Maelstrom Coil** | 157 raw, 47 Thunder | Lagiacrus Mantle ×1, Hyper Lagiacrus Piel ×2, Deathly Shocker ×3 |

## Chitinweave upgrade tree

Forge **Chitinweave** in the Greatbow category. Use **Upgrade Equipment** to turn it into **Razorweave**, then choose **Bastionwing** or **Voltwing**. Bastionwing can advance to **Queen’s Aegis**. Voltwing is an optional Thunder branch and is never consumed by the Seltas Queen path. To own both final forms, upgrade two copies of Razorweave. Every named form appears as Lv 1.

| Stage | Greatbow | Raw | Affinity | Element | Cost | Materials |
|---|---|---:|---:|---|---:|---|
| Forge | Chitinweave | 61 | +15% | — | 3,150z | Vespoid Wing ×3, Hornetaur Shell ×3, Konchu Shell ×4 |
| G rank | Razorweave | 123 | +20% | — | 17,000z | Vespoid Razorwing ×3, Hornetaur Razorwing ×3, Konchu Cortex ×4 |
| Physical branch | Bastionwing | 166 | +15% | — | 29,000z | Konchu Cortex ×6, Monster Essence ×4, Shocking Extract ×2 |
| Physical final | Queen's Aegis | 177 | +15% | — | 42,000z | S.Queen Hardclaw ×3, S.Queen Cortex ×5, S.Queen Moonlash ×1 |
| Thunder final | Voltwing | 145 | +20% | Thunder 38 | 29,000z | Shocking Jelly ×5, Vespoid Razorwing ×3, Monster Essence ×2 |

**Bastionwing** favors raw damage on targets that resist thunder. **Voltwing** applies thunder damage with every greatarrow. Use Paralysis Coating separately to build paralysis. Either Razorweave choice costs 49,150z from scratch.

**Queen’s Aegis** reinforces Bastionwing with [Seltas Queen](https://mhgu.kiranico.com/monster/65376) armor and a hooked Moonlash. Its boosted Exhaust Coating gives qualifying hits at least 12 exhaust buildup. Select Bastionwing under **Upgrade Equipment** to finish the physical line for **91,150z** from scratch.

Great Thunderbugs in G rank can drop Shocking Jelly, Monster Essence and Shocking Extract. Hub G2 **Hit the Lights** also awards Shocking Jelly.

## New monster forges

| Weapon | Monster | Raw | Affinity | Element | Cost | Materials |
|---|---|---:|---:|---|---:|---|
| Kingspyre | Rathalos | 96 | +25% | Fire 32 | 30,750z | Rathalos Wing ×2, Rathalos Carapace ×4, Rathalos Ruby ×1 |
| Gilt Razor | Seregios | 100 | +40% | — | 35,250z | Seregios Airblade ×2, Seregios Slavescale ×5, Seregios Wingtalon ×2 |
| Siegefall | Lao-Shan Lung | 136 | -10% | Dragon 18 | 72,000z | Lao-Shan Hardhorn ×2, Lao-Shan Cortex ×5, Lao-Shan Megaclaw ×3 |
| Emberbill | Yian Kut-Ku | 60 | +10% | Fire 14 | 3,900z | Giant Beak ×1, Kut-Ku Ear ×2, Flame Sac ×2 |
| Thornshriek | Yian Garuga | 83 | +30% | Fire 18 | 20,250z | Sharpened Beak ×1, Garuga Wing ×3, Garuga Tail ×2 |
| Blue Streak | Velocidrome | 63 | +30% | — | 2,700z | Velocidrome Claw ×3, Velocidrome Hide ×2, Velociprey Scale ×4 |
| Fanglock | Gendrome | 65 | +10% | — | 4,200z | Gendrome Fang ×3, Gendrome Hide ×3, Paralysis Sac ×2 |
| Skyneedle | Kirin | 82 | +45% | Thunder 40 | 39,750z | Kirin Azure Horn ×2, Kirin Mane ×4, Kirin Hide+ ×3 |
| Abyssal Coil | Lagiacrus | 94 | +10% | Thunder 22 | 29,250z | Shell Shocker+ ×3, Lagiacrus Horn+ ×2, Lagiacrus Scale+ ×5 |

## Earlier monster forges

| Weapon | Monster | Raw | Affinity | Element | Cost | Materials |
|---|---|---:|---:|---|---:|---|
| Hornstake | Diablos | 108 | +0% | — | 22,500z | Majestic Horn ×1, Diablos Fang ×4, Diablos Carapace ×3 |
| Nightwatch | Malfestio | 62 | +55% | — | 6,300z | Malfestio Wingtalon ×2, Malfestio Tailfeather ×2, Sleep Sac ×2 |
| Nightspike | Nargacuga | 64 | +80% | — | 8,100z | Nargacuga Cutwing ×2, Narga Tailspike ×3, Nargacuga Blackfur ×3 |
| Frosttusk | Barioth | 78 | +25% | Ice 16 | 18,000z | Amber Fang+ ×2, Barioth Carapace ×4, Freezer Sac ×2 |
| Cinderedge | Glavenus | 91 | +10% | Fire 24 | 27,750z | Glavenus Tailpiece ×1, Glavenus Pyroshell+ ×3, Glavenus Carapace ×4 |
| Stormhowl | Zinogre | 86 | +20% | Thunder 26 | 26,250z | Zinogre Shocker+ ×2, Zinogre Horn+ ×2, Zinogre Electrofur ×4 |
| Dreadhorn | Diablos | 160 | -30% | — | 57,000z | Diablos Hardhorn ×2, Diablos Chine ×4, Diablos Tailcase+ ×2 |
| Silktide | Mizutsune | 78 | +20% | Water 22 | 24,750z | Mizutsune Fin+ ×3, Mizutsune Purplefur+ ×4, Bubblefoam+ ×3 |
| Eclipse | Gore Magala | 87 | +65% | Dragon 20 | 32,250z | Gore Magala Feeler+ ×2, Gore Magala Wing+ ×4, Gore Magala Nyctgem ×1 |
| Comet Lance | Valstrax | 108 | +10% | — | 66,000z | Valstrax Lancewing+ ×3, Valstrax Spineshell+ ×4, Valstrax Helixtail ×1 |
| Black Ruin | Fatalis | 149 | +5% | Dragon 42 | 97,500z | Fatalis Evil Eye ×1, Fatalis Hardhorn ×3, Fatalis Fellwing ×4 |

## Choosing a shot

- **Kingspyre** combines Fire 32 with 25% affinity on a single hit.
- **Gilt Razor** adds 25 motion value when you release in the first 7 ticks (about 0.23 seconds) after full draw. Wait for the cue before releasing.
- **Siegefall** adds 35 motion value after holding full draw for another 0.8 seconds. This stacks with the Guild hold bonus.
- **Emberbill** carries Fire 14. An Exhaust Coating hit now adds 12 buildup instead of the standard 8. Uncoated shots add none.
- **Thornshriek** applies 50 buildup instead of 40 on a successful Poison Coating roll.
- **Blue Streak** caps recovery at 20 ticks (0.67 seconds). Faster style recoveries still apply.
- **Fanglock** boosts Paralysis Coating on an early forge.
- **Skyneedle** launches a single Thunder 40 greatarrow at 1.5 times ordinary speed.
- **Abyssal Coil** uses a piercing thunder arrow. Shoot along a long target for repeated contacts.
- **Nightwatch** boosts Sleep Coating. **Nightspike** extends the Adept precision window to 12 ticks.
- **Cinderedge** boosts Blast Coating. Bring it for explosions when blast buildup reaches the monster’s threshold.
- **Stormhowl** boosts Paralysis Coating. Bring it to create openings for the party.
- **Dreadhorn** has the highest raw attack. Negative affinity can weaken individual hits.
- **Silktide** draws in 3.2 seconds after planting. The Aerial replant keeps its existing fast draw.
- **Eclipse** pairs high affinity with dragon damage.
- **Comet Lance** fires a single fast piercing arrow. Aim along the monster’s longest axis for more contacts.
- **Black Ruin** combines endgame raw attack with the highest dragon damage of the set.

# Greatbow v0.2.0 progression audit

## v0.2.0 candidate results

**All 111 levels passed the live smithy run.** The candidate fixes the Greatbow Art header and moves the first Glavenus Tailedge requirement to Cinderedge Lv 2. This is a local development build. The published v0.1.1 r2 profile is unchanged.

### Smithy and equipment

| Isolated run | Observed result |
|---|---|
| HR5 with supplied High Rank parts and zero Tailedges | Forged Cinderedge for 27,750z with one Tailpiece, three Pyroshell+ and four Carapaces. Lv 2 required one Tailedge, four Hellshells and two Molten Bursas. The smithy denied the upgrade with missing materials. |
| HR10 with supplied materials and 8,000,000z | Forged all 29 starters and a second Chitinweave. The 30 purchases cost 701,775z. The saved box had all 30 weapons. |
| Restart of that HR10 copy | Bought every upgrade. The 82 distinct steps plus a second Razorweave cost 3,310,750z. The game stored 21 named evolutions, six Lv 3 weapons, Gilded Sting, Queen’s Aegis and Voltwing. |
| Second restart | Opened the equipment box with Voltwing equipped and all 30 Greatbows present. Switched to Petrified Bow. Triple Volley I showed **Bow Only** and the Greatbow Arts were absent. |
| Gilded Sting | Heavenfall, Siegebreaker and Dragonstake each displayed **Greatbow Only**. Dragonstake II persisted after saving and restarting. |

All Greatbow purchases together cost **4,012,525z** on the full-tree copy. An additional ordinary Petrified Blade bought during menu navigation cost 1,275z, four Iron Ore and one Earth Crystal. Its separate equipment row and two ore scraps were verified. The final balance was 3,986,200z. The two smithy batches matched the exact expected material counts and spending. Individual purchases were driven through the game menus, with receipts checked at each batch boundary. The first 19 equipment records stayed unchanged.

The earliest documented material sources now put 14 forges in Low Rank, 11 in High Rank and four in G Rank. Including upgrades, those counts become 15, 23 and 73. These estimates include parent requirements.

### Quest-counter checks

The tests used offline town starts, ordinary counters, departure gates and results screens. No forced quest launch was used for these candidate checks.

| Quest | Observed result |
|---|---|
| Village 1★ · Wipe Out! | The HR1 hunter spoke with the chief and opened the quest counter. The quest had no fee. Abandonment preserved Petrified Greatbow and the item box. The chief’s 1,500z allowance explains the change from 255z to 1,755z. |
| Hub 7★ · Stop the Wheel | The HR83 hunter entered with Nightwatch and Heavenfall I. The 1,600z contract fee reduced the balance from 1,184,133z to 1,182,533z. Abandonment restored exactly 1,184,133z. |
| Pub G4 · Ends of the Earth | Entered the Sanctuary and returned after abandoning. The balance returned to 1,184,133z. |
| Pub G4 · Arena Allegiances | The quest was absent on the existing hunter. A second copy enabled only Yukumo request flag 1390. The normal counter accepted the quest. Three faints led to failure and a saved return to the Pub. Only the 5,700z fee was lost. The balance was 1,178,433z, with the same item box and Heavenfall I. The earlier scripted departure crash did not recur. |
| Hub 1★ · Jurassic Frontier Harvest Tour | The HR1 hunter cleared the tour with Petrified Greatbow and sent eight stacks to the box. The saved balance rose from 1,755z to 1,767z. |
| Hub 4★ · Jurassic Frontier Harvest Tour | The HR5 fixture had no High Rank counter access. A clean copy of the existing HR83 hunter cleared the quest with Nightwatch, sent four stacks to the box and saved with 1,184,145z. |
| Pub G1 · Jurassic Frontier Harvest Tour | Delivered the ticket and sent four stacks to the box. Saved with 1,184,145z, four additional Raw Meat, one Worm and one Mystery Bone. |

The second occupied hunter slot remained byte-identical in all three HR83 quest profiles. Normal access to the G4 request still needs a hunter who earned that unlock. The HR10 and HR5 fixtures used staged progression. These runs do not measure farming time or ordinary campaign pacing.

### Reproduction

Use the `--full-tree` option of `tools/audit_greatbow_progression.py` with the private candidate run directory. The smithy and Art checks use All, Restart, Second, Mid, Arts and Third. The quest checks use Low, Trial, Ranks, Hub and G4. The script compares saved balances, equipment, Art slots and exact box gains for these specific runs. Drops can vary in a fresh run. The combined Hub save verifies the net change across the two abandonments and the G1 clear. Add `--tables` to include the price and source tier for each step. The [progression matrix](Greatbow%20progression%20matrix.md) lists the resulting 111 recipes.

The candidate passed 97 native checks at two load addresses. The new check inspects the Art panel formatter argument for every ID from 0 to 191. IDs 71–79 and 191 use Greatbow. The other 182 preserve the original text pointer. The ordinary Bow was checked in game. The release profile does not expose a separate Magnet Spike smithy category.

Candidate subsdk3 SHA-256 is `797c1f80990c32934b7c651d9214bcd4518f6b0addfac58ffb57107e3569075f`. The tested menu patch matched the installer’s 15-category transformation. The development files and saves are excluded from the repository.

## Original v0.1.1 r2 baseline

The following observations describe the earlier build before the corrections above.

The December 27, 2026 audit used the v0.1.1 r2 release profile on MHGURecomp 0.20.5 with English MHGU 1.4.0. v0.2.0 is the target milestone. Each run used its own disposable save, configuration and input stream. Scripted controller inputs drove the live game. Quest tests used scripted entry and normal in-game results screens. No production hunter was modified.

## Smithy receipts

| Hunter copy | In-game action | Purchases | Starting → saved zenny |
|---|---|---:|---:|
| HR1, existing Low Rank fixture | Forged and equipped Petrified Greatbow. A second purchase was blocked. | 1 | 1,530 → 255 |
| HR5, staged High Rank | Forged Petrified and upgraded through Lv 3. Adamant Spine appeared at 18,000z and was blocked for missing materials. | 3 | 125,000 → 119,475 |
| HR10, staged G Rank | Forged Shearwake, took Chitinweave through Razorweave to Voltwing, and took Vespersting through Lv 2 and Lv 3 to Gilded Sting. | 8 | 900,000 → 731,500 |
| HR10, separate copy of the same starting save | Chitinweave → Razorweave → Bastionwing → Queen’s Aegis. The smithy reported maximum upgrade. | 4 | 900,000 → 808,850 |
| HR83, existing two-hunter fixture | Forged Nightwatch, registered set 34, switched to Harbinger’s Battlebow set 1 and restored set 34. | 1 | 1,190,433 → 1,184,133 |

The 17 purchases covered **14 distinct levels**. Each row passed a before/after check of total zenny and exact material quantities. The two Petrified forges each credited two ore scraps. The initial HR1 purchase used three Iron Ore and two Earth Crystals. The staged hunters had supplied currency, materials and progression flags. Early pilot copies that reverted to HR1 were excluded. Both corrected ranks persisted. The funded G Rank copy could see all 29 forge entries.

The HR83 switch moved decorations between the box and sockets. Combined counts were conserved. The second occupied hunter slot was byte-identical. Nightwatch, set 34 and Heavenfall I were present after a full restart. The extension file was unchanged by that restart.

## Quest outcomes and saves

| Run | Verified outcome | Limit |
|---|---|---|
| HR1 · Village 206, Vaulting Outlaw | Abandoned, returned and saved. Equipment and item box matched. | The balance increased by 100z, exactly the listed fee. Scripted entry did not show a normal payment. Repeat at the counter before signing off on refunds. |
| HR5 · Village 201, Jurassic Frontier Harvest Tour | Delivered the Paw Pass Ticket, claimed eight stacks, saved and returned with Petrified Lv 3. The save gained 12z and 12 items across five item IDs. | A gathering clear on a High Rank hunter. This does not establish a High Rank combat clear. |
| HR10 · Village 640, Advanced: The Golden Pair | Three faints against the two Rajang triggered failure. Returned to Bherna and saved with Gilded Sting, all three Rank III Arts, unchanged equipment, box and 731,500z. | Village arena failure. Normal Hub fees remain unchecked. |
| HR10 · Hub G4 11480, Arena Allegiances | Forced departure from town failed at the same null function call with Gilded Sting, a standard weapon and an empty mod profile. | Inconclusive for Greatbow. Retry through a legitimately unlocked Hub counter. |

The standalone Hunter Import tool created five new isolated profiles from the abandon, clear, failure, Queen’s Aegis and veteran cases. Each working copy and its Original snapshot matched the selected files byte for byte. Sources stayed unchanged. The veteran check included the companion file and pre-migration backup.

## Original Hunter Arts defect

Equip Nightwatch, open the house item box, choose Register Hunter Art and highlight Heavenfall I. The header reads **Magnet Spike Only**. The Art can still be equipped, saved and reloaded. The same restriction appeared in the Gilded Sting selection flow. Striker saved Heavenfall III, Siegebreaker III and Dragonstake III, and all three appeared on the quest HUD.

The candidate results above cover the correction and Rank II restart.

## Catalog and source coverage

The compiled validator passed 95 checks across two relocation addresses, including Greatbow tree links, upgrade costs, all 111 levels, Art eligibility, six styles and standard Bow separation. The release module SHA-256 was `f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2`. Its icon expectations exclude two later development weapon types. The integration harness uses matching native modules and shared build inputs. It does not exercise the entire retail UI.

The data audit counted **55 named forms, 29 direct forges and 82 upgrades** (56 level increases and 26 named transitions). All 111 parent links and the 110 custom material lists agreed with the separate recipe export. Petrified Lv 1 uses the inherited Bow recipe and was checked in game.

The local carve and regular quest reward tables matched 235 of 241 material IDs. For the remaining six, the following sources cover part breaks and drops.

| Required material | Additional source |
|---|---|
| [Sharpened Beak](https://mhgu.kiranico.com/item/5994d) | Low Rank Yian Garuga head break |
| [Brach Obliterator](https://mhgu.kiranico.com/item/5b686) | G Rank Raging Brachydios claw break |
| [Kirin Azure Horn](https://mhgu.kiranico.com/item/4886a) | High Rank Kirin head break |
| [Kirin Azure Peak](https://mhgu.kiranico.com/item/97709) | G Rank Kirin head break |
| [Lao-Shan Hardhorn](https://mhgu.kiranico.com/item/860ed) | G Rank Lao-Shan Lung horn break |
| [Pawprint Ticket](https://mhgu.kiranico.com/monster/6e3b6) | G Rank Melynx drop |

The [Majestic Horn](https://mhgu.kiranico.com/item/dde96) also has a High Rank Diablos head-break source. Including that source avoids treating Hornstake as G Rank only.

**Original Cinderedge recipe.** The base forge asks for a Glavenus Tailedge, a [G Rank tail carve](https://mhgu.kiranico.com/monster/6aa56). Its two upgrades ask for the earlier Tailpiece alongside G Rank parts. If the line should start in High Rank, move the Tailedge requirement to an upgrade and use Tailpiece at the forge. The v0.2.0 candidate above applies that change.

| Earliest source coverage | Direct forges | Upgrades | Total levels |
|---|---:|---:|---:|
| Low Rank | 14 | 1 | 15 |
| High Rank | 10 | 12 | 22 |
| G Rank | 5 | 69 | 74 |

The [level-by-level checklist](Greatbow%20progression%20matrix.md) includes all parent requirements and materials. Its tier is the earliest point supported by the sampled sources along the full path. Advanced Village quests were excluded from star-based estimates. Other gathering, trading and break rewards may allow an earlier craft. Actual quest access, key-item flags and the time needed to farm each path remain open.

## Repeating the baseline checks

From the Greatbow directory run `python tools/audit_greatbow_progression.py` for the source catalog. Add `--tables PATH` for the MHGU_Editor data directory and `--trials PATH` for private audit copies. The latter expects LR, Mid, Late, Control, Veteran, Abandon, Tour, ReloadG, ReloadV and Arena directories, each with before/system and save/save_0/system. It checks this specific set of receipts. No saves are distributed.

For compiled checks use `tools/validate_tonfa_native_module.py` with the matching build, baseline, main, resident and report paths. Supply `--generated PATH` when the shared catalog JSON files live outside the checkout.

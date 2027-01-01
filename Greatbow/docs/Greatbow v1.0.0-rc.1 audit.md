# Greatbow v1.0.0-rc.1 verification

This is a Windows x64 prerelease for the supported MHGURecomp 0.20.5 build with English MHGU 1.4.0 data. The installer creates a separate profile. Use the same candidate on both ends of a hunt.

## Compatibility and installation

- Tested fresh installations with downloads from the upstream publishers and with local copies of the pinned Definitive Edition 3.1.1 core and Magnet Spike 0.1.0-beta.7.5 archives. The installed runtime files matched across both paths.
- Compared 58 resource archives by decompressed content, 22 other mod files and three feedback files against the development profile. Checked the separate smithy patch for 14 stock categories plus Greatbow.
- Setup refused an unsupported executable and an occupied destination. The source profile and its saves remain separate. The installer does not import hunters automatically.
- Checked nine isolated v0.1.1 hunter sets with the importer’s save validator. All nine passed. A separate fixture with mismatched linked gear was rejected. The importer requires all running game instances to close before copying a save.
- The regression pass covered 273 automated tests, 111 native checks, the feedback executable tests and eight multiplayer test suites. Multi-peer fixtures do not replace full hunts.

## Uneven ground

Recorded ten solo shots in quest 807 using the candidate installer before the network validation fix. One was an Emergency Release. Across the sampled locked draws, the hunter root stayed fixed. Through launch, the largest measured tip-to-ground error was 0.00014 game units. Two sloped plants placed the tip below the hunter root at different ground heights. Recovery also crossed elevation changes. This measures sampled points on one map.

## Two-player field test

The first session exposed a network validation issue. Emergency Release fired on the owner but its motion value fell below the accepted range for remote playback. The fix accepts the existing Emergency Release combination of motion 95, recovery 32 and distill 0. Other validation and duplicate suppression remain in place.

The retest used two installed clients on the same PC with separate test hunters in Great Maccao quest 10106. Each hunter fired 11 shots. The other client applied each shot exactly once at the owner's power. The 22 launches included six Emergency Releases, 15 standard shots and one precision shot. Maximum measured bow heading difference was below 0.003 degrees and launch velocity heading difference was below 0.00001 degrees.

After area changes, the one confirmed Great Maccao impact in area 2 had identical recorded coordinates on both clients. Both reported 1,197 HP at the final sample and exited normally. This was a playback and impact check. It did not cover a quest clear, a four-player live hunt or an internet connection under congestion.

## Balance freeze

The installed native combat module matches the v0.9.5 build byte for byte. The three-second standard draw, planted movement lock, strafe, armor, damage and affinity are unchanged.

| Component | SHA-256 |
| --- | --- |
| Native subsdk3 | `08740a8fc803454c0e41d748f5e4bc13dd5656bcdd36461c6189e01856f1a04d` |
| GreatbowFeedback.dll | `9807f226f438903165d7aafa92b5235166afa5a067271efb17a26ee593e51c2f` |

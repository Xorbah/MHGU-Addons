# Third-party notices

This repository contains the Greatbow portion of the shared weapon project. Project code uses [GPL-3.0-or-later](LICENSE).

- The Python helpers in `vendor/` and the inactive reference policy in `config/upstream_magnet_beta75_reference.json` come from [MHGURecomp Magnet Spike](https://github.com/403JT/MHGURecomp-Magnet-Spike) by 403JT and contributors. The beta.7.5 source archive, upstream paths and hashes are recorded in [vendor.lock.json](vendor.lock.json). These GPL-3.0-or-later helpers derive from [MHGU Definitive Edition](https://github.com/Scrimas/MHGU-Definitive-Edition) by Scrimas and contributors, pinned to `209959bcf08f9d54be25b92ba8b6346d70cd57d8`. Original attribution, including Paxlord's AAN parser, remains in the sources.
- The native adapters follow the interrupted-register ABI and VFP save and restore layout from Magnet Spike beta.7.5. The equipment tables are source inputs to the shared weapon module.
- The engine module API header is from MHGURecomp by Rokk under the [MIT license](Circular%20HUD/MHGURecomp-LICENSE.txt). The Vulkan setup in Greatbow Feedback was adapted from Circular HUD.
- MinHook and its disassembler components retain [their original notices and licenses](Circular%20HUD/minhook/LICENSE.txt).
- NumPy, Pillow, Unicorn, Vulkan headers and compilers are separate dependencies under their respective licenses.

Monster Hunter names, game assets, designs, animations and other game content belong to their respective owners. The project code license does not cover them. Game archives, generated game resources and game executables are excluded.

# Quest 303 native control

The two solo recordings show Tetsucabra (em066) crossing the Area 3 to Area 2 trail with native action 2/89 and entering 2/29 at the exit. The map uses one merged room, so both labels refer to geographic positions. Neither recording starts at the spawn. The second starts closer, about 1,947 units away. There is no evidence of a need to steer this encounter.

Place the Python script, test and reduced controls beside the Trek travel_floor.py module. Use the same Python, NumPy, arcpack and sbc dependencies as Trek. Supply local merged collision and optionally the quest and species archives for the original spawn and map-hit records. The tool only reads these files.

    python -B tetsu_32.py --tools /path/to/de/tools --collision /path/to/m01.arc --quest /path/to/q0000303.arc --enemy /path/to/em066_00.arc
    python -B test_tetsu_32.py -v

For the packed-terrain regression, set TREK_COLLISION to the merged m01.arc and include the DE tools directory in PYTHONPATH. The tests without those inputs check only the two saved controls and refusal cases. To compare the reduced CSV against the original captures, add --originals Midnight.csv Outbound.csv. The reduced fixture keeps the actor fields, frame and trial names from the two run prefixes and the first turn. It omits hunter information and paths.

The two sets of 283 and 298 run samples end within 30 units of the same exit. Root chords cross no XZ void or center wall. Near the overlap the sample heights change by 43.90 and 48.93 units respectively. A straight line between these sparse readings exceeds the 10-unit vertical tolerance once per run. This does not establish a jump, teleport or every intervening frame. Sampling gaps reach 15 and 26 recorded frames.

The optional --header travel_32.h writes a new one-way TravelPoint reference, independent of either hunt's steering. The 263 stations start at the registered spawn projected to the floor. The side rails at ±400 use a 170-unit elevation tolerance. The output retains Trek's lower binned minimum half-width of 360. A conservative wall prism centered at the root has no contacts at radius 400. Moving the prism 190 units along the estimated heading produces eight flags at radius 400 and none at 300. The yaw-based prism on the actual runs also flags many segments at 400 and none at 300. These are sensitivity checks using nominal templates, not measured engine scale, active selection or a guarantee of body clearance. The reference is offline only, with no runtime registration, quest changes or multiplayer claim.

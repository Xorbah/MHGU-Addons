# Portable test fixtures

Run these 29 tests from the Expedition tools folder using Python 3.11 or later. They use the standard library and the Python modules in that folder.

```sh
python -B -m unittest test_conversion test_overlap test_projection
```

## Synthetic survey

`survey.json` models three rooms, two lighting variants and five exits. The two exits from room 6 to room 4 have different arrival variants. One has no matching arrival. The label `m22` identifies this case within the tests. The layout is invented and contains no game coordinates. Each empty arrival object stands for one available arrival.

## Reduced two-player reports

`tandem.json` and `ridgeway.json` retain selected measurements from the project's archived Tandem and Ridgeway verification reports. Tandem exercises paired hits and a finishing blow with five points of excess damage. Ridgeway exercises the post-clear menu reset and two airborne retries that held the same position. Both retain their original warnings and failed checks.

The reductions retain the fields used by `conversion_readiness.trial`, including its fixed two-player checklist keys. Each reduced report produced the same complete return value from that function as its full source report. Raw logs, captures, executable addresses, game assets and installation paths are excluded. The reports support regression tests only. They cannot independently verify a hunt or qualify a new map.

The overlap tests replace contacts and correction events in memory to exercise timing boundaries. The conversion and projection tests also construct camera inputs and failure cases in memory. The tests leave the JSON files unchanged.

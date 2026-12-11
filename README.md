# One Image: The Fridge at 3 A.M.

[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/Devfina05/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d-r2/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/Devfina05/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d-r2/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

3:00 a.m. inside the fridge. Under the bulb's interrogation spotlight, a
milk carton points an accusing finger at a pink-frosted cake with a fresh
bite taken out of it, while a cheese wedge examines the crumb trail through
a magnifying glass. The cake sweats and looks away. The milk has frosting
on its chin. Around them, pickles sleep in their jar, a nosy egg watches,
and the leftovers hold their nightly meeting.

## How it works

`main.py` is a pure Python standard-library program — no packages, no
network, no randomness, no timestamps. It rasterises the scene with a small
scanline painter (rects, ellipses, polygons, thick lines, a tiny bitmap
font) at 2x resolution, box-downscales to 1024x1024 for clean edges, and
encodes a PNG with `zlib`. Every run produces byte-identical output.

## Run

```sh
python3 main.py            # writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output)
python3 main.py --verify   # regenerates twice; checks PNG validity, 1024x1024,
                           # <= 1 MiB, chunk CRCs, and byte-identical output
```

Output: one 1024x1024 PNG, well under the 1 MiB gate.

Entered for the make.fun bounty
[One Image: The Fridge at 3 A.M.](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d).
MIT licensed.

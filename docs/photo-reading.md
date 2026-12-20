# Photo reading

How to train and measure the networks that read a real table. The reasons behind the design are in two decisions: [how photos are read](decisions/20261219-photo-reading.md) and [how a whole table is scanned](decisions/20261220-whole-table-scan.md).

## Parts

| Part | Role |
|---|---|
| `packages/splendor-photos` | Reads photos in the app. Does not need PyTorch |
| `training/src/splendor_training/photos` | Composes scenes, trains and measures the networks |
| `models/photos` | Trained networks: `detector.onnx`, `reader.onnx`, `counter.onnx` |

The detector looks twice: first at the whole photo, then at the area where it found the game, so that small cards and tokens become larger. Whether a part is a card or a noble is decided by the reader, because they look alike at an angle. The counter also decides about the color of tokens and rejects what is not a token, because it sees them larger than the detector.

`splendor-photos` works in three steps, each in its own module:

| Module | Input | Result |
|---|---|---|
| `reader.py` | One photo | Cards, covered cards, backs, nobles and stacks, in pixels |
| `stitch.py` | What was read in all photos | One map of the table, in millimetres |
| `zones.py` | The map and the number of players | The shared board, the bank and the things of each player |

## Pictures of the game

Keep them outside of the repository, because the artwork is copyrighted. Training needs one flat picture of every part, named by its number in the engine:

```
parts/cards/00.png … 89.png    order of CARDS in crates/splendor-engine/src/data.rs
parts/backs/00.png … 02.png    levels 1–3
parts/nobles/00.png … 09.png   order of NOBLES
parts/tokens/00.png … 05.png   diamond, sapphire, emerald, ruby, onyx, gold
```

Three more folders are optional, but they bring training closer to your photos:

```
parts/surfaces/      photos of an empty table, without any parts
parts/surroundings/  things that lie around the game, such as the box or the edge of the table
parts/stacks/        photographed stacks, named like 5_ruby_1.jpg after the number and color of tokens
```

A picture of a stack has the stack exactly in the middle and is twice as wide and tall as it. The counter needs all heights from 1 to 7. Never put stacks from photos used for measuring there.

Photograph the parts from above on a plain background, then cut them out and name the results:

```bash
cd training
uv run python -m splendor_training.photos.sheets <folder with photos> <folder for pictures>
```

Measure a token with a ruler and set `TOKEN_RADIUS` and `TOKEN_THICKNESS` in `photos/components.py`. Tokens are counted by the height of their stack, so these sizes must match the game. The thickness is best measured on a stack of seven, because it includes the gaps between tokens.

Check the pictures of tokens by eye: the artwork must lie exactly in the middle, with a plain rim of even width around it. In the first pictures the rim was slightly too narrow, which was one of the reasons why the counter saw too many tokens.

## Training

```bash
cd training
uv run python -m splendor_training.photos --parts <folder>            # all three networks
uv run python -m splendor_training.photos counter --parts <folder>    # only one
```

Training resumes from the last checkpoint in `SPLENDOR_DATA`. `--run` names the folder of the run, and `--start` continues with the networks of another run, for example after adding pictures.

## Measuring

```bash
uv run python -m splendor_training.photos.evaluate --parts <folder>    # composed photos
uv run python -m splendor_training.photos.evaluate --photos <folder> --labels <folder>   # real photos
```

Each real photo has a JSON file of the same name in the folder with labels. It lists everything in view:

```json
{
  "table": "first game",
  "parts": [
    { "kind": "card", "owner": "table", "id": 12 },
    { "kind": "card", "owner": "player 1", "covered": true, "could_be": [16, 19, 21] },
    { "kind": "deck", "owner": "table", "level": 2 },
    { "kind": "reserved", "owner": "player 1", "level": 3 },
    { "kind": "noble", "owner": "table", "id": 3 },
    { "kind": "tokens", "owner": "player 1", "color": "ruby", "count": 2 }
  ]
}
```

`could_be` lists cards that look the same from the top; one of them is enough. Leave out what cannot be told from the photo, such as a card lost in glare. Photos with the same `table` are measured once more after joining them, separately for the shared table and for each player.

Cards, covered cards, backs, nobles and tokens are reported separately. A color of tokens counts as right only when the sum of all its stacks is exact. Mistakes that the app would not mark as uncertain are counted apart, because the person is likely to miss them.

Results on real photos are in [the report](results/20261220-whole-table-accuracy.md).

## Taking photos

- Take a photo of the whole table from the side of every player. What is far away or hidden by glare in one of them is near in another. Far stacks of tokens are often missed, so each needs a photo from its own side.
- Bought cards may overlap, as long as their points and gems stay in view.
- Hold the phone at about 45° to the table. In composed photos the first counter was right for 9 in 10 stacks at 45–60°, but only for half of them when seen almost from above, where the edges are hidden.
- Avoid the reflection of a lamp on cards and tokens.
- The bank may stay in the box. Its tokens are left out, and the app works out what the bank has from the tokens of the players.
- Keep whole stacks inside the picture.

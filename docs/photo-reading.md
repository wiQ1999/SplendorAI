# Photo reading

How to train and measure the networks that read a real table. The reasons behind the design are in [the decision](decisions/20261219-photo-reading.md).

## Parts

| Part | Role |
|---|---|
| `packages/splendor-photos` | Reads photos in the app. Does not need PyTorch |
| `training/src/splendor_training/photos` | Composes scenes, trains and measures the networks |
| `models/photos` | Trained networks: `detector.onnx`, `reader.onnx`, `counter.onnx` |

## Pictures of the game

Keep them outside of the repository, because the artwork is copyrighted. Training needs one flat picture of every part, named by its number in the engine:

```
parts/cards/00.png … 89.png    order of CARDS in crates/splendor-engine/src/data.rs
parts/backs/00.png … 02.png    levels 1–3
parts/nobles/00.png … 09.png   order of NOBLES
parts/tokens/00.png … 05.png   diamond, sapphire, emerald, ruby, onyx, gold
```

Photograph the parts from above on a plain background, then cut them out and name the results:

```bash
cd training
uv run python -m splendor_training.photos.sheets <folder with photos> <folder for pictures>
```

Measure a token with a ruler and set `TOKEN_RADIUS` and `TOKEN_THICKNESS` in `photos/components.py`. Tokens are counted by the height of their stack, so these sizes must match the game.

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
uv run python -m splendor_training.photos.evaluate --photos <folder>   # real photos
```

Next to each real photo lies a JSON file of the same name:

```json
{ "cards": [12, 45], "nobles": [3], "tokens": [4, 4, 2, 0, 1, 5] }
```

Cards, nobles and tokens are reported separately. A color of tokens counts as right only when the sum of all its stacks is exact. Mistakes that the app would not mark as uncertain are counted apart, because the person is likely to miss them.

Take photos of tokens at about 45° to the table. In composed photos the counter is right for 9 in 10 stacks at 45–60°, but only for half of them when seen almost from above, where the edges are hidden.

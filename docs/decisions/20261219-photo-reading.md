# How photos are read

ID: 20261219-photo-reading · Status: przyjęte

Fills in the details of photo reading from [the project vision](20261218-project-vision.md).

## Decision

Three small networks work one after another, on the processor:

| Network | Input | Output |
|---|---|---|
| Detector | Whole photo, longer side 1024 pixels | Corners of every card and noble, box around every stack of tokens with its color |
| Reader | One straightened card or noble | Which of the 90 cards, 3 backs or 10 nobles it is |
| Counter | One stack | 1–7 tokens |

The reader and the counter cut their input from the original photo, because numbers and the edges of tokens are too small after scaling down.

*Changed by [how a whole table is scanned](20261220-whole-table-scan.md).* **One photo shows one area:** the shared table, or the things of one player. The app then knows whose tokens it counts, and everything is larger in the picture.

## Training images

- Scenes are composed by a virtual camera from flat pictures of the owned copy. Stacks are drawn as separate tokens with random shifts and leaning, so the exact count is always known.
- Tests use **stand-ins**: invented artwork with the layout of real cards. They contain no copyrighted material and are generated when needed.
- Results on composed photos only show that the method works. Accuracy is claimed only from real photos that were not used in training.

## Reasons

- **Own small detector instead of a ready one.** It returns four corners instead of an upright box, which is needed to straighten cards. Popular YOLO packages by Ultralytics use the AGPL licence, which would restrict public hosting.
- **Counting is separate from finding.** Networks that find objects merge tokens lying on top of each other.
- **Networks start from ResNet-18** trained on ImageNet and available in torchvision under the BSD licence.
- **ONNX Runtime** runs them in the app. Unlike the networks of the bots, they are too large for [plain Rust](20261219-networks-in-rust.md), and only a few runs per photo are needed. PyTorch stays out of the app.

## Consequences

- Every uncertain part is marked, and the person accepts the reading before it fills in the form.
- Tokens in the bank are compared with those of the players. A difference is shown, not corrected.
- Cards of a player must not cover each other, because the numbers would be hidden.
- Without the files in `models/photos`, the app hides photo reading and works as before.

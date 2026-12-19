# Networks run in plain Rust

ID: 20261219-networks-in-rust · Status: przyjęte

Changes one item of [the project vision](20261218-project-vision.md): models are exported to `safetensors` instead of ONNX.

## Decision

Networks are small (about 850,000 weights) and are computed by about 250 lines of Rust. Only training uses PyTorch and the graphics card.

## Reasons

- A search asks for one position at a time and waits for the answer. One evaluation takes 10–15 µs on the processor, less than sending it to a graphics card and back.
- Most inputs are zero. The first layer only adds the weights of the features that are true.
- The app needs no additional libraries, and the code can still be compiled to WebAssembly.

## Consequences

- The network exists twice, in Rust and in Python. Tests in `training` compare their results.
- Larger networks would need batches and a graphics card. Reconsider this decision then.
- On x86, the project is compiled for processors with AVX2, see `.cargo/config.toml`.

# Original clipping engine

The local product stack runs clipping jobs with `/opt/openshorts/main.py`,
mounted read-only from the workspace's `openshorts/` reference snapshot.
Python loads the engine's sibling modules from that directory. Clipn's API,
dashboard, model-settings adapter, and social scheduler remain in `product/`.
The engine source itself is not patched.

Source: https://github.com/mutonby/openshorts
The bundled snapshot has no Git metadata; its exact Python file hashes are
recorded in `openshorts-engine-manifest.json`. This is not an automatic update
to the latest upstream release.

`CLIPN_ENGINE_SCRIPT` is applied when launching both new and recovered jobs.
An invalid configured path fails explicitly rather than using a different
engine silently. Removing the variable restores the product entry point.

Local CPU execution uses upstream's `WHISPER_CPU_THREADS=1` option with the
same small/int8 model and decoding settings. Downloaded speech models persist
in `.model-cache/huggingface`, outside the image and generated outputs.

Start from the workspace root:

```sh
docker compose -f compose.product.yml up -d --build --no-deps backend
```

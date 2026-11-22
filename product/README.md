# ClipFoundry

ClipFoundry is a local-first video clipping workspace. Its core clip-selection
flow can use a local Gemma model through Ollama, so you do not need a paid model
API key for that step. Processing still depends on your computer, storage and
power. The configured model can also suggest transcript-based clip effects;
visual AI suggestions and Remotion effect configurations require an
image-capable model. YouTube title analysis and descriptions can use the
configured model; AI thumbnail artwork and publishing still need their
respective providers.

This product copy is based on the OpenShorts MIT-licensed project. The upstream
license and notice are preserved in [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
The separately licensed upstream `cloud/` directory is not included. ClipFoundry
is an independent product prototype and is not affiliated with OpenShorts.

## Run with Docker Compose

1. Install Docker Desktop and start Ollama on the host.
2. Download a model, for example `ollama pull gemma3:4b`.
3. From the workspace root, start the product copy:

   ```sh
   docker compose -f compose.product.yml up --build
   ```

4. Open [http://localhost:5176/#app](http://localhost:5176/#app).

The dashboard is on port `5176`; the local API is on `8001`. Generated videos
and local settings are stored in `product/output/` and uploaded source files in
`product/uploads/`. Keep those directories backed up if you want to retain your
projects. The API is bound to localhost by the provided Compose file.

## Models

Open Settings and choose **Local Gemma**. The default endpoint is
`http://host.docker.internal:11434/v1` and the default model is `gemma3:4b`.
Use **Check model** to confirm that the endpoint lists the selected model.
Alternatively, choose a compatible public HTTPS endpoint and supply your own
provider key. Provider usage may be billed by that provider. Changes apply to
new jobs. Silent or sparse-speech footage also needs an image-capable model;
Gemma 3 supports this path when served through a compatible endpoint.

## Social posting and channel monitoring

The product Compose stack includes Postiz as a separate self-hosted social
publishing service. Follow [the setup guide](social-publisher/README.md) to set
secrets, connect accounts and add a Postiz API key in ClipFoundry. Postiz owns
its calendar, channel credentials and delivery status. ClipFoundry can check
the API connection and list channels, but it does not yet submit generated clips
directly to Postiz. The existing local queue still uses optional Upload-Post
credentials. Platform app approvals and any provider fees remain separate.

The channel monitor reads public YouTube feeds. It starts from the current
uploads when enabled, then can clip later uploads after you confirm that you
own or have permission to use them. Publishing remains off unless you explicitly
enable auto-publish.

## Current limits

This is a prototype. It does not include ClipFoundry accounts, hosted
subscription billing, the proposed $5 plan, direct social-platform OAuth, or
verified end-to-end provider delivery. See the workspace's
[`docs/feature-parity.md`](../docs/feature-parity.md) for the implementation
inventory and known gaps.

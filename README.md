# Clipn

[Restore after a reset](START-HERE-AFTER-RESET.md) · [Project context for future sessions](AGENTS.md)

This workspace keeps the OpenShorts MIT project as a reference under
[`openshorts/`](openshorts/) and a separate, modified product copy under
[`product/`](product/). The copy preserves upstream notices and excludes the
commercially licensed `cloud/` code. See [`product/NOTICE`](product/NOTICE),
[`product/LICENSE`](product/LICENSE), the [source audit](docs/source-audit.md),
and the [feature parity ledger](docs/feature-parity.md).

ClipFoundry is a local-first prototype, not yet the finished $5/month hosted
service. Local clip processing does not meter clips or require model API
spending when using Gemma on the user's machine. BYOK model providers can bill
separately. The product stack includes the separate, self-hosted Postiz social
publisher; the existing ClipFoundry queue still uses its optional Upload-Post
adapter. Direct ClipFoundry-to-Postiz scheduling and our billing system are
not implemented.

## Run the reference app

Start local Ollama (Gemma 3 4B):

```sh
sh start-model.sh
```

Then run the unmodified OpenShorts reference app:

```sh
docker compose -f compose.local.yml up --build
```

Open http://localhost:5175/#app.

## Run the ClipFoundry product copy

Copy `.env.social.example` to `.env` at the workspace root and set the two
Postiz secrets before starting the product. See
[`product/social-publisher/README.md`](product/social-publisher/README.md) for
the first-time Postiz account and social-channel setup.

With Ollama running as above:

```sh
docker compose -f compose.product.yml up --build
```

Open http://localhost:5176/#app. The backend listens on localhost port 8001;
Postiz is at http://localhost:4007.
Model preferences, posting settings, channel monitor state and the local project
library and Postiz API key are kept in `product/output/.product/`; generated
media is under `product/output/` and Postiz data in Docker volumes.

In Settings, choose Local Gemma or a compatible BYOK provider. Autopilot can
monitor a public YouTube uploads feed after you acknowledge your rights to the
source videos; it only auto-clips future uploads by default. You can separately opt in
to auto-publishing through Upload-Post after selecting the profile, networks and
daily posting hour. Postiz offers its own full calendar and social account
management. After saving the Postiz API key and connecting channels, the
ClipFoundry Schedule screen uploads finished clips and submits scheduled posts
to matching Postiz channels.

## Evidence and known gaps

The [local pipeline record](docs/local-verification.md) documents a successful
Gemma run on a synthetic speech sample. That was against the reference app; it
does not verify this product copy's UI build, the scheduler against a live
social account, real-speaker framing quality, hour-long input, or hosted
subscription operation. See the parity ledger for feature-by-feature status.

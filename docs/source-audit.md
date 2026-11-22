# OpenShorts source audit

Inspected 2026-11-21 at commit `b3cd947bc48ad1fc8093bb8f8291b9fb02e9bb2f`.
Findings below are static source observations, not runtime results.

## Product direction

Target: remove per-clip API spend as an entry barrier. Local mode uses the
customer's hardware without a model API key for core clip selection. BYOK mode
sends analysis to a customer's provider, whose fees remain separate. The owner
has deferred subscription architecture and pricing. Postiz is included as a
separate self-hosted social publisher under AGPL-3.0; Upload-Post remains for
the existing ClipFoundry schedule queue until direct Postiz publishing is built.

Local compute is not literally costless or unlimited in speed: available memory,
storage, electricity and processing time determine capacity. Keep that distinct
from artificial clip quotas. Price viability has not been established.

## Findings and evidence

| Area | Source observation | Consequence |
| --- | --- | --- |
| Core license | Root `LICENSE` is MIT; `NOTICE` excludes `cloud/`. | Retain upstream copyright and license notices when reusing core code. |
| Cloud license | `cloud/LICENSE` restricts third-party paid services and paid redistribution without a separate agreement. | Build our subscription, account and scheduling services independently; do not ship this research image as the product. |
| Local LLM | `llm_backend.py` implements OpenAI-compatible chat completions, schema validation and structured-output fallbacks. | Reuse the existing abstraction; local-model support alone is not a new moat. |
| Provider selection | `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` select local or hosted compatible endpoints. | The core already supports both proposed analysis modes at configuration level. |
| Vision gap | `llm_backend.py` and README section 6 identify Gemini-only layout and screen-content stages; silent-video selection was also Gemini-only upstream. | ClipFoundry now sends timestamped frame contact sheets to image-capable OpenAI-compatible models for silent/sparse-speech footage. Auto layout and screen-content interpretation still need separate local implementations and evaluation. |
| Transcription/rendering | `requirements.txt`, `main.py`, and `Dockerfile` use faster-whisper, scene detection, tracking and FFmpeg. | Ordinary speech clipping has reusable local processing components. |
| Social publishing | `app.py` calls `api.upload-post.com` for uploads, profiles, analytics and schedules. | Existing publishing is not independent of Upload-Post; direct platform connectors are new work. |
| Upload cap | `app.py:54` sets `MAX_FILE_SIZE_MB = 2048`; upload handlers enforce it. | The current source does not satisfy a promise of no file-size limits. Implement resource-aware ingestion before making that claim. |
| Retention | `app.py` defaults self-hosted job retention to 86400 seconds and has disk cleanup controls. | Durable user-owned projects and explicit storage controls need design and implementation. |
| Compatible-model cost display | Upstream `llm_backend.generate_json` returns zero estimated cost and `local: True` for all compatible endpoints. | ClipFoundry now marks only local mode as zero model API cost; BYOK results show provider billing with unknown cost instead of a false $0. |
| Extra renderer | `render-service/package.json` includes Remotion; Dockerfile builds it separately. | It is optional in the evaluation profile; review its licensing before commercial packaging. |
| Dependency review | `requirements.txt` includes Ultralytics and downloaded model weights. | Root MIT is not a complete dependency/model license audit; verify those terms before distribution. |

The website screenshot describes hosted plans. The repository also offers a
self-hosted core with local LLM support. These are distinct offerings; the
evidence does not support saying all OpenShorts use requires a subscription.

## Reconstruction boundary

Keep this upstream checkout unchanged as a reference. Extract the MIT core into
a separately named product only after tracing cloud imports and dependency
licenses. Merely setting `BILLING_ENABLED=false` is not a distribution boundary:
the upstream Dockerfile copies the whole checkout, and optional routes such as
`app._cloud_cfg()` still reference `cloud.config`.

### Product-tree reconciliation

A path-by-path file inventory against the pinned checkout found 539 source
files. The product copy omits all 41 files under `cloud/` (including its
separate commercial license) and 26 non-cloud assets: upstream demo videos/GIFs,
the OpenShorts demo movie and screenshot, the hosted-domain verification file,
the OpenShorts analytics loader, the public MCP registry manifest that points
to OpenShorts hosting, and its unusable paid-cloud Compose override. All other
pinned non-cloud file paths are present. This is source-tree evidence only: it
confirms the reusable source was copied comprehensively, not that its features
work in the new product.

The reverse-engineer-anything skill routes ordinary source-repository analysis
to normal repository tools. For the requested REA setup, CLI 6.10.1 is installed
under NVM Node 24.22.1; the official Node tarball checksum was verified. The
REA skill is installed and the Codex MCP registration is aligned. A broad
`rea doctor` check reports unrelated native-analysis engines and other-client
registrations as missing; those are not configured or required for this source
checkout. No packaged OpenShorts binary was analyzed. The ClipFoundry browser
shell was inspected, but backend and provider runtime evidence is still needed.

## Implementation sequence

1. Prove one speech video works locally, with real model inference and exported
   captioned clips. Measure runtime, peak memory and output quality on this Mac.
2. Extract the reusable core with preserved attribution. Audit dependencies,
   remove cloud imports from the product build, and establish a reproducible build.
3. Implement local/BYOK onboarding, provider checks, model-download progress,
   correct cost labeling and an explicit capability list for each mode.
4. Replace fixed upload restrictions with chunked/file-based ingestion, disk
   preflight, a resumable queue and user-controlled project retention.
5. Connect generated clips to Postiz's public API, then verify scheduling,
   cancellation, status refresh, retry safety and live delivery. The current
   API-key check and channel listing are only the first integration step.
6. Defer subscription entitlements until the owner decides the architecture and
   price. Do not reuse restricted cloud billing code.

The direct social APIs, local Gemma quality, full dependency licenses, billing
economics and end-to-end runtime remain unverified. A local scheduler also needs
the user's computer awake; reliable unattended posting needs a separate hosted
scheduler and possibly temporary media storage.

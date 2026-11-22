# ClipFoundry implementation status

Updated 2026-11-21. The product is an independent workspace copy of the OpenShorts MIT core, with a separate UI entry and a small set of local product adapters. It is a prototype, not a production clone or subscription service. Upstream work remains in `openshorts/` and is not edited.

## Present in the product copy

- Core clipping and dashboard component families copied from the MIT source project. This includes ingestion, clipping, vertical rendering, captions, editing, hooks, translation, thumbnail and AI-short tools, MCP/API surfaces, and the existing social-related UI/routes. Feature presence in source is not proof of end-to-end operation.
- Local Gemma or compatible BYOK model settings, persisted on the backend; provider keys are not returned from the API. BYOK requires a public HTTPS endpoint. Speech-first clip selection, transcript-based AI edit suggestions, and YouTube title/description work can use the configured text model; silent/sparse-speech clip selection, automatic layout choice, per-shot screen analysis, on-screen hook grounding, and generated Remotion effects can use the configured image-capable compatible model.
- The dashboard now shows the core model as ready only after the local backend confirms the selected model is reachable and listed. This check does not run inference, and actual clip quality remains unverified on this product copy.
- Clip result cost labels now distinguish local inference (no model API fee) from BYOK provider billing; unknown BYOK costs are no longer presented as $0.
- Local projects, history and editor state.
- A local scheduled-post queue, optional Upload-Post credentials saved in a private settings file, shared with the existing post-now and analytics flows, idempotent submissions, cancel, and an ambiguous-outcome review state.
- A separate Postiz source checkout and self-hosted Compose service, with its own database/media volumes, localhost-only web port, required secrets, ClipFoundry API-key check/channel discovery, and a direct clip-to-Postiz scheduling adapter. The adapter uploads finished clips, matches connected channels, and submits scheduled posts with provider settings. Live provider delivery still depends on connected social accounts and platform approvals.
- A local YouTube RSS monitor with channel configuration, rights acknowledgement, safe baseline on enable, feed refresh, manual clip submission, and opt-in polling for future uploads. An additional explicit opt-in can schedule one finished clip per day through the configured Upload-Post profile.
- Distinct ClipFoundry app entry, title, navigation, MCP identity, local gallery labels, generated AI metadata, ZIP downloads and Compose service names. The reference checkout link remains explicit attribution to the MIT upstream.
- Upstream MIT license and notice retained; the commercial `cloud/` directory is absent from the product copy.

## Not yet delivered or verified

- A hosted product, authentication, subscription billing, payment lifecycle, customer support, licensing/packaging, or upgrades. Subscription architecture and final price are intentionally deferred; the earlier ~$5/month idea is only a hypothesis.
- Live ClipFoundry-to-Postiz delivery has not been verified against a real social account. Social platform OAuth app credentials, approvals, and any platform costs remain separate.
- The existing Upload-Post queue still depends on an Upload-Post account, API availability, policies and fees; its account connection and live posting have not been verified.
- Twitch channel monitoring and direct platform OAuth/API integrations. YouTube feed access, automatic processing and publishing have not been verified end to end.
- Every OpenShorts hosted/cloud feature as an independent replacement. Read [the parity ledger](feature-parity.md) for source-only, dependency-bound and unimplemented families.
- The dashboard production build and lint pass; the local browser preview confirmed the ClipFoundry shell, model-readiness copy, dynamic upload-limit wording and Settings navigation. Python syntax checks cover the local adapters and app; both Compose files validate. The full Compose stack now builds and runs locally, with ClipFoundry and Postiz responding on their localhost ports. Live Ollama inference, social account delivery, and provider flows still require user credentials and connected accounts. Cost display now labels local versus BYOK model usage without treating unknown BYOK prices as zero. The upstream public MCP registry manifest and unusable cloud override were removed from the product copy. REA CLI 6.10.1 is installed under NVM Node 24.22.1, and its skill and Codex MCP registration are aligned. REA's broad doctor check also reports unrelated analysis engines and registrations for other clients missing; no native binary analysis was needed for this source repository.
- Gemini image generation is still required for generated thumbnail artwork. YouTube publishing still uses Upload-Post.
- Performance, quality or storage testing across long videos, multiple speakers, low-memory computers, silent-video contact sheets, automatic layout choice, screen analysis, on-screen hook grounding, generated effects, YouTube title generation, and diverse input codecs. The compatible-model paths have not been runtime-verified here. Gemini remains the fallback and is still required for other dependent editing tools.

## Claims to use

Accurate for the current code direction: “Run clip selection with a local model; no per-request model API key is needed in local mode.”

Do not claim: “100% free,” “unlimited compute,” “$5/month available,” “direct posting to all social networks,” or “complete feature parity.”

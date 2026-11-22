# Feature parity inventory

Scope: static inspection of OpenShorts checkout `b3cd947bc48ad1fc8093bb8f8291b9fb02e9bb2f`, 2026-11-20. This is a reconstruction checklist, not a parity claim. Source presence does not establish working behavior. Hosted features may differ from this commit. Every row requires an acceptance test in our product before it can be marked complete.

ClipFoundry-specific implementation status and current environment limits are in [product-status.md](product-status.md). The product copy adds model preference, local project state and local posting adapters; the route/UI presence below still needs product-level end-to-end verification.

Status vocabulary: **verified upstream** means observed in the prior local synthetic-speech test; **source only** means code/routes exist but have not been exercised here; **new implementation** means independent replacement is needed. Restricted cloud code is reference material and must not be copied into the commercial product.

## Feature families

| Family | Required behavior | Evidence | Current status / dependency |
|---|---|---|---|
| Ingestion | File upload, URL input, source rights acknowledgement, source quality warning, duration/clip-count controls, source start/end, webhook delivery, API upload slots | `app.py` process/upload routes; `MediaInput.jsx` | File ingestion verified upstream; other variants source only. yt-dlp, FFmpeg, optional cookies/proxy |
| Core clipping | Word-timed transcription, scene detection, scored moments, titles/descriptions, clip boundaries, vertical render, subtitle burn, ZIP export | `main.py`, `llm_backend.py`, `app.py`; `ResultCard.jsx` | Synthetic speech→captioned clip verified upstream. Product local/BYOK modes now cover transcript scoring and sample-frame vision for silent/sparse-speech sources; cost labels distinguish local inference from provider-billed BYOK. Product runtime, local visual quality and real-speaker framing remain unverified |
| Framing | General crop, speaker/face tracking, split/panel layouts, screencast, camera inset, automatic layout, scene-specific reframe, pro-mode switching | `ReframeEditor.jsx`, `reframe_v2.py`, `panel_layout.py`, `screencast_layout.py`, `pro_mode.py` | Source only; automatic layout choice and per-shot screen analysis now use the configured image-capable compatible model in local/BYOK mode, falling back to Gemini otherwise. Other Gemini-powered grounding/reframe decisions remain; runtime quality is unverified |
| Editor | Transcript and EDL retrieval, recut, prompt-based edit, rerender, scene inspection, reframe controls, original source access | `ClipEditor.jsx`, `editor.py`, `recut.py` | Text-model AI effects edits now use the configured compatible model in local/BYOK mode and apply through the deterministic filter builder; hosted mode remains managed Gemini. Recut/editor runtime behavior is unverified |
| Captions | Styles, fonts/colors/position, regeneration/removal, word timing and visual preview | `SubtitleModal.jsx`, `RemotionPreview.jsx`, subtitle routes | Default burned captions verified; editing/styles source only |
| Hooks/effects | Hook text styling/placement, hook removal/editing, generated effects, preview and final render | `HookModal.jsx`, `hooks.py`, Remotion composition files, effect/render routes | On-screen hook grounding and generated Remotion effect segments can use the configured image-capable model in local/BYOK mode; Gemini remains fallback. Other features and optional Remotion rendering need runtime verification |
| Translation/dubbing | Supported-language discovery, translated/dubbed clips | `TranslateModal.jsx`, translate routes | Source only; external voice/translation dependencies require live verification |
| Social distribution | Account/profile connection, platform selections and metadata, post now, scheduled posts, polling, cancellation, week scheduling, TikTok draft notice | `ScheduleWeekModal.jsx`, `TikTokDraftNotice.jsx`, social routes; `product_scheduler.py`, `product_social_settings.py`; Postiz in `product/social-publisher/postiz/` | Postiz is bundled as a separate AGPL-3.0 scheduler. ClipFoundry can upload generated clips and submit scheduled posts for connected channels. Live delivery and provider-specific OAuth remain unverified. Upload-Post remains available as a legacy adapter |
| Social analytics | Account analytics, post analytics and impressions | `SocialAnalyticsCard.jsx`, social analytics routes; `product_social_settings.py` | Local Upload-Post credentials are wired into the existing cache-summary endpoint and Settings card; live metrics freshness is unverified |
| Autopilot | Channel/source monitoring, settings, discovered-video list, manual run, automatic clipping and posting | `AutopilotTab.jsx`; `LocalAutopilot.jsx`; `local_autopilot.py`; cloud API declarations | Local public YouTube RSS monitoring, manual clip, opt-in auto-clip and opt-in Upload-Post auto-scheduling added; Twitch and live-feed/publishing verification remain |
| YouTube Studio | Upload/analyze video, frame selection, titles, image concepts/descriptions, thumbnail generation, publish and status | `ThumbnailStudio.jsx`, thumbnail routes | Title analysis/refinement and descriptions can use the configured local/BYOK model; Gemini image generation and Upload-Post publishing still need their providers. Runtime verification remains |
| AI Shorts / UGC | Analyze business URL, script generation, actors, custom actor photo upload, actor options/gallery, voices, generated short videos, posting | `SaaShortsTab.jsx`, `saasshorts.py`, saasshorts routes | Source only; Gemini, fal.ai, ElevenLabs, optional storage/posting |
| Galleries | UGC gallery, public video detail/share pages, gallery cards | `UGCGallery.jsx`, `Gallery.jsx`, `GalleryCard.jsx`; `/gallery`, `/video/{video_id}` | Source only; remote gallery/storage dependencies |
| Projects/history | Project list, saved editor state, history, restore archived source/project | `HistoryTab.jsx`; `product_workspace.py`; projects/history routes | Local project list, saved editor state and local restore added; UI flow unverified |
| Accounts | Login, Google OAuth, magic links, login-method discovery, account/profile, onboarding survey, account deletion | `LoginModal.jsx`, `AccountPage.jsx`, `ProfileMenu.jsx`, `OnboardingSurvey.jsx`, `DeleteAccountCard.jsx` | Cloud-only UI source is copied but the licensed account backend is excluded; no ClipFoundry account system exists |
| Subscription lifecycle | Plans, checkout, portal, invoices, trials, top-ups, usage, cancellation, pause/unpause/resume, retention offers, payment webhooks | Billing-related UI and cloud API declarations | Not implemented. Subscription architecture and final pricing are deferred by the product owner |
| Agent/API access | HTTP/stdio MCP, upload, processing, status, clip list, quota, subtitles, recut and publishing tools; API key lifecycle; OAuth consent/discovery | `mcp_server.py`, `mcp_stdio.py`, `ApiKeysCard.jsx`, `McpConnectCard.jsx`, `OAuthConsent.jsx` | Local MCP/API surface is copied and now identifies as ClipFoundry; public service, cloud auth/key lifecycle and OAuth discovery need independent hosted services |
| Free utilities | YouTube/TikTok transcript, YouTube metadata tools | `free_tools.py` | Source only; video extraction/model calls as applicable |
| Settings/onboarding | Provider keys, model selection at config level, tutorials, advanced-feature notices, local/cloud capability display | `App.jsx`, `ModelSettings.jsx`, `SocialSettings.jsx`, `ClipTutorial.jsx`, `AdvancedBanner.jsx`; `model_settings.py` | Core readiness now requires a successful model-list check and refreshes after settings changes; build/lint pass; live inference and provider behavior still require configured local models or credentials |
| Public website | Landing, pricing, platform/use-case/comparison pages, legal/privacy/refund/report pages, site navigation and consent | `Landing.jsx`, `Legal.jsx`, `SiteNav.jsx`, `CookieBanner.jsx`, `dashboard/public` | Source only. Requires our own copy, identity and accurate claims |
| Operations | Health/readiness, queue/concurrency, cancel/retry paths, worker handover, media authorization, archive/retention, metrics, logs, email notifications, unsubscribe, support/admin actions | `app.py`, worker modules, cloud module inventory | Local backend routes are present, but ClipFoundry runtime operations are unverified; hosted mail, metrics, support and admin workflows need independent services |

## API route inventory

Routes below were found as literal decorators. This is not a runtime OpenAPI dump; mounted prefixes, dynamically registered routes, static mounts and CLI commands require a second reconciliation pass.

### Core app (`app.py`)

```text
GET /api/media-url
POST /api/media-token
GET /health
GET /health/ready
POST /internal/worker/claim
GET /internal/worker/jobs/{job_id}
GET /internal/worker/jobs/{job_id}/transcript
GET /internal/worker/jobs/{job_id}/scenes
GET /internal/worker/jobs/{job_id}/source
POST /internal/worker/jobs/{job_id}/log
PUT /internal/worker/jobs/{job_id}/file
POST /internal/worker/jobs/{job_id}/done
GET /api/config
POST /api/uploads
PUT /api/uploads/{upload_id}
DELETE /api/uploads/{upload_id}
POST /api/process/estimate
POST /api/process
GET /api/status/{job_id}
GET /api/source-url/{job_id}
GET /api/source/{job_id}
GET /api/jobs/{job_id}/download-all
POST /api/projects/{job_id}/restore
POST /api/edit
GET /api/clip/{job_id}/{clip_index}/transcript
GET /api/clip/{job_id}/{clip_index}/edl
POST /api/clip/rerender
POST /api/clip/mode
GET /api/clip/{job_id}/{clip_index}/scenes
POST /api/clip/reframe
POST /api/render
GET /api/render/{render_id}
POST /api/effects/generate
POST /api/subtitle
POST /api/subtitle/remove
POST /api/hook
GET /api/translate/languages
POST /api/translate
POST /api/social/post
GET /api/social/post-status/{request_id}
GET /api/social/user
GET /api/social/analytics
GET /api/social/analytics/posts
GET /api/social/analytics/impressions
GET /api/social/scheduled
DELETE /api/social/scheduled/{job_id}
POST /api/thumbnail/upload
POST /api/thumbnail/analyze
POST /api/thumbnail/titles
POST /api/thumbnail/generate
GET /api/thumbnail/frames/{session_id}
POST /api/thumbnail/describe
POST /api/thumbnail/publish
GET /api/thumbnail/publish/status/{publish_id}
POST /api/saasshorts/analyze
POST /api/saasshorts/actor-upload
POST /api/saasshorts/actor-options
GET /api/saasshorts/gallery
POST /api/saasshorts/post
GET /gallery
GET /video/{video_id}
GET /api/saasshorts/actor-gallery
POST /api/saasshorts/generate
GET /api/saasshorts/status/{job_id}
GET /api/saasshorts/voices
```

### ClipFoundry local product adapters

These routes are new product code; the `product/` prefix here is a feature
boundary, not an HTTP URL prefix. Every product-specific endpoint requires a
localhost request because local state and saved provider data belong to the
single-user app.

```text
GET /api/product/model
PUT /api/product/model
POST /api/product/model/check
GET /api/product/social
PUT /api/product/social
GET /api/product/social/profiles
GET /api/product/postiz
PUT /api/product/postiz
GET /api/product/postiz/check
GET /api/product/postiz/integrations
GET /api/product/schedules
POST /api/product/schedules
DELETE /api/product/schedules/{identifier}
GET /api/product/autopilot
PUT /api/product/autopilot
GET /api/product/autopilot/videos
POST /api/product/autopilot/sync
POST /api/product/autopilot/run
GET /api/projects
PUT /api/projects/{job_id}/state
GET /api/history
```

Local schedule delivery uses the selected Upload-Post adapter. It is not a
direct social-platform connector and its remote delivery remains unverified.

### Cloud reference declarations (independent backend required)

```text
POST /api/keys
GET /api/keys
DELETE /api/keys/{key_id}
POST /api/auth/magic-link
POST /api/auth/magic-link/verify
POST /api/auth/exchange
POST /api/auth/login-method
POST /api/auth/review-login
POST /api/auth/attribution
GET /api/me
DELETE /api/account
GET /api/autopilot
PUT /api/autopilot
GET /api/autopilot/videos
POST /api/autopilot/run
GET /api/billing/plans
POST /api/billing/checkout
POST /api/billing/end-trial
POST /api/billing/portal
GET /api/billing/invoices
POST /api/stripe/webhook
GET /api/billing/retention-offer
POST /api/billing/retention-offer/accept
POST /api/billing/pause
POST /api/billing/unpause
POST /api/billing/resume
POST /api/billing/cancel
GET /unsubscribe
POST /unsubscribe
GET /api/auth/google
GET /api/auth/google/callback
POST /api/onboarding/survey
POST /api/social/connect
GET /api/projects
PUT /api/projects/{job_id}/state
GET /api/history
GET /.well-known/oauth-protected-resource
GET /.well-known/oauth-protected-resource/mcp
GET /.well-known/oauth-authorization-server
GET /.well-known/oauth-authorization-server/mcp
GET /.well-known/openai-apps-challenge
POST /oauth/register
GET /oauth/authorize
GET /api/oauth/client/{client_id}
POST /api/oauth/deny
POST /api/oauth/authorize
POST /oauth/token
POST /oauth/revoke
```

Support router local paths: `GET /users`, `GET /users/{user_id}`, `GET /users/{user_id}/activity`, `GET /actions`, `POST /users/{user_id}/actions/{action}`. Resolve its mounted prefix and access control before implementing an equivalent.

Utilities/agent transport: `GET /api/tools/youtube-transcript`, `GET /api/tools/tiktok-transcript`, `POST /api/tools/youtube-metadata`, `POST /mcp`, `GET /mcp`.

MCP advertised tool names: `process_video`, `create_upload`, `get_job_status`, `list_clips`, `get_quota`, `add_subtitles`, `recut_clip`, `publish_clip`.

## Dashboard component inventory

All files discovered under `dashboard/src/components/` at inspection time:

```text
SubtitleModal MediaInput CancelPlanModal CookieBanner KeyInput GalleryCard
TikTokDraftNotice AutopilotTab TranslateModal InvoicesCard LoginModal
ApiKeysCard Gallery HistoryTab StarBanner ScheduleWeekModal TopUpModal
ReframeEditor McpConnectCard ProfileMenu ResultCard SourceCost
DeleteAccountCard OnboardingSurvey PricingSection SaaShortsTab OAuthConsent
WatermarkModal SocialAnalyticsCard UsageMeter PlanChoiceModal PricingPage
TrialGate RemotionPreview TrialUpgradeModal SiteNav AdvancedBanner
ProcessingAnimation ClipEditor AccountPage UGCGallery ThumbnailStudio
HookModal ClipTutorial ui/Modal ui/SegmentedControl ui/StepIndicator
```

App navigation includes `dashboard`, `schedule`, `autopilot`, `saasshorts`, `ai-agent`, `ugc-gallery`, `thumbnails`, `history`, and `settings`. Local mode supplies independent Schedule, Autopilot and Library implementations; managed account flows are not part of the product copy. A commented Gallery tab is not evidence of a currently accessible feature.

## Completeness checks still required

1. Reconcile this literal route list against runtime OpenAPI in local and licensed cloud modes; trace dynamic registration and router prefixes.
2. Inspect every UI action, option, modal, error/empty state and responsive navigation path. A component filename alone does not prove its behavior.
3. Record expected input/output contracts and tests for every feature; include cancellation, retry, restart, retention and authorization cases.
4. Check CLI, MCP stdio, free-tool public routes, SEO route generation and renderer endpoints separately.
5. Verify external integrations with authorized credentials and test accounts. No account connection or paid generation has been tested.
6. Verify actual hosted UI for differences from this pinned source without assuming inaccessible features or hidden plans match.

No family should be silently removed because it is costly or cloud-dependent. Mark it as pending independent implementation or needing credentials, and explicitly distinguish local alternatives from parity with an external generative model.

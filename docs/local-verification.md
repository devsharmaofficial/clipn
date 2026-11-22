# Local pipeline verification — 2026-11-20

## Result

The real OpenShorts pipeline completed locally with no Gemini or Upload-Post
key. Successful job: `032466bf-7b9e-4315-b123-286751b21be6`.

| Measurement | Observed |
| --- | --- |
| Host | Apple silicon, 16 GiB unified memory |
| Runtime | Project-local Ollama 0.40.16; Docker Desktop |
| Selection model | Gemma 3 4B, 16384 context; Ollama reported 100% GPU |
| Input | 45.44 seconds, original synthesized speech over solid-color video |
| Selection | Two LLM calls; one selected moment, 1.08–18.52 seconds |
| Output | 17.5 seconds; 1080×1920; H.264 video and AAC audio |
| Captions | Burned into output; sampled frame visually checked |
| Runtime | 117.89 seconds pipeline; 126.1 seconds observed by polling runner |
| Decode verification | Full exported video decoded with FFmpeg, no errors |
| Provider charges | No paid inference provider configured; local compute only |

## Evidence

- `artifacts/smoke-job.json`: successful job ID.
- `artifacts/smoke-status.json`: terminal status, logs, selection and metadata.
- `artifacts/smoke-clips.zip`: downloaded API export.
- `artifacts/local-gemma-clip.mp4`: extracted captioned video.
- `artifacts/clip-preview.png`: sampled captioned frame.
- `smoke-test.py`: repeatable API test with model readiness check.

These artifacts remain on this machine and are ignored by Git. The source video
was generated specifically for testing; no user video or external social account
was uploaded or connected. The captioned clip is deliberately a plain background,
not a demonstration of visual framing quality.

## Setup failures resolved

The first synthetic-video attempt lacked speech-engine sandbox access; a new
fixture was generated successfully with access. The initial Gemma download hit
a DNS error and completed on retry. The first pipeline job reached Ollama before
the model was installed; the test runner now checks readiness before submission.

An attempt to run upstream adapter unit tests found pytest absent from the
runtime image; that suite was not run. The verification above is a real
integration test, not a claim that the full upstream suite passes.

## Remaining work

This establishes a working speech-to-captioned-clip research base. It does not
establish quality on podcasts, multiple speakers, other languages, silence,
hour-long inputs or small-memory computers. No peak-memory measurement was
collected. The selected clip's editorial quality still needs human evaluation.
The commercial license/dependency review, independent product packaging,
subscription backend and direct social connectors remain as recorded in the
source audit. Upstream's 2 GB upload and retention behavior are still present.

## Running and stopping

The app is at `http://localhost:5175/#app`. Restart the model with
`sh start-model.sh`, then the app with `docker compose -f compose.local.yml up -d`.
Stop the app with `docker compose -f compose.local.yml down` (without `-v`,
which would delete its named data volumes). Stop the foreground model server
with Ctrl-C in its terminal. A service manager for automatic startup is not yet
configured.

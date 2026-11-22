# ClipFoundry product brief

## Promise

A local-first clipping app for creators who cannot afford a metered model API to find out whether clipping is for them. ClipFoundry runs its core clip selection against a model on the creator's own machine. Subscription architecture and final price are deferred; do not present the proposed ~$5/month idea as an available plan. Local inference can still use electricity, disk, and hardware. BYOK provider use may be charged by that provider.

## Intended product shape

- Local Gemma mode: no provider API key and no app-imposed clip quota. Runtime throughput, hardware and available storage still set practical limits.
- BYOK mode: compatible provider endpoint and key, with the provider's own usage billing.
- Local library and editing state stored alongside generated media.
- Optional YouTube channel monitor: new uploads can be clipped automatically after an explicit rights acknowledgement; publishing is off by default and requires its own explicit opt-in.
- Optional social scheduling and opt-in autopilot posting. Current prototype sends through Upload-Post, which requires a separate account, credentials and supported profile. Direct platform OAuth is future work.
- Subscription architecture and final price are deferred. The earlier ~$5/month idea is only a hypothesis; billing, cancellation and a hosted service have not been built or validated.

## Product constraints

- ClipFoundry brand and interface are distinct from OpenShorts.
- The upstream OpenShorts MIT copyright and license are preserved in the product copy. Its `cloud/` directory is excluded because that directory has a separate commercial license.
- Do not advertise API-backed BYOK as free, unlimited compute, direct social integrations, or live billing until implemented and verified.
- Build on a private product copy, not by modifying the upstream reference checkout.

See [the feature parity ledger](docs/feature-parity.md) and [product status](docs/product-status.md).

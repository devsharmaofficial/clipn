# ClipFoundry social publisher

This folder contains the upstream [Postiz](https://github.com/gitroomhq/postiz-app)
source as a separate service. ClipFoundry opens its full scheduler at
`http://localhost:4007`; the ClipFoundry Settings page can also check the Postiz
API key and list connected channels.

The source is pinned at commit `6be4874631fea453f99115a78fd543c71820ab45`
(2026-11-20). Compose builds that checkout locally rather than pulling a moving
`latest` image.

## Start it

1. Copy the workspace's `.env.social.example` to `.env` at the workspace root.
   If `.env` already exists, add these variables to it rather than replacing it.
2. Replace both required Postiz secrets with different random values.
3. Start the product stack from the workspace root:

   ```sh
   docker compose -f compose.product.yml up --build
   ```

4. Open Postiz from ClipFoundry Settings or visit `http://localhost:4007`.
   Create the first account, then set `POSTIZ_DISABLE_REGISTRATION=true` in
   `.env` and restart the stack.
5. Connect accounts in Postiz. Create an API key under Settings → Developers,
   allow your server's public IP if Postiz asks for an IP allow-list, then save
   the key in ClipFoundry Settings.

The Postiz web port is bound to localhost. This bundled setup is for local use;
public deployment needs HTTPS, a public Postiz URL, secure secrets, provider
OAuth apps, backups and an access-control plan. Provider app review and any
social network fees remain separate.

## License

Postiz is licensed under AGPL-3.0. Its original source, license and history are
kept in `postiz/`. Changes made for this bundle are limited to its local Compose
configuration. If ClipFoundry is offered as a network service with this Postiz
instance, make the corresponding Postiz source available to its users as the
license requires. ClipFoundry's OpenShorts-derived core retains its own MIT
notices.

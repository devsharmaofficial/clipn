# ClipFoundry: start here after the Mac reset

This workspace contains two codebases: the OpenShorts reference under
`openshorts/`, and the ClipFoundry product under `product/`. The Postiz source
is included at `product/social-publisher/postiz/`. Their source files and
license notices are part of this repository; runtime data and credentials are
not.

## Before erasing the old Mac

1. Push this repository to a **private GitHub repository** after creating one
   (or ask Codex to connect this local repo to the URL you choose).
2. Confirm the GitHub page shows the latest commit and that it includes
   `START-HERE-AFTER-RESET.md`, `compose.product.yml`, `product/`, and
   `openshorts/`.
3. Separately save any credentials you want to reuse in a password manager or
   encrypted backup. The repository deliberately ignores `.env`, model
   settings, social credentials, OAuth client secrets, and Postiz data. Never
   commit them. If credentials are not backed up, create/revoke them again
   through their provider consoles after reset.
4. Decide whether to keep generated clips and uploaded videos. They are local
   runtime files under `product/output/` and `product/uploads/`, and are not
   included in Git. Copy only the media you want to retain to an external
   drive.

If the GitHub push is not complete before the reset, copy
`ClipFoundry-pre-reset.bundle` to an external drive. It contains the committed
source and history. On the new Mac, restore it with:

```sh
git clone /path/to/ClipFoundry-pre-reset.bundle clippingtool
```

The bundle is an offline fallback and is ignored by Git; do not add it to
GitHub. Remove it after a confirmed GitHub push to save space.

## On the reset Mac

1. Install Git, Docker Desktop, and (if you want free local inference) Ollama.
2. Clone your private GitHub repository and enter its folder:

   ```sh
   git clone <your-private-repository-url> clippingtool
   cd clippingtool
   ```

3. Create `.env` from the safe template and replace the placeholders:

   ```sh
   cp .env.social.example .env
   ```

   Set fresh `POSTIZ_JWT_SECRET` and `POSTIZ_DB_PASSWORD` values. Restore or
   recreate any Postiz social provider OAuth app credentials you plan to use.
4. Start the app:

   ```sh
   docker compose -f compose.product.yml up --build
   ```

5. Open ClipFoundry at <http://localhost:5176/#app> and Postiz at
   <http://localhost:4007>. Create the initial Postiz account, then close
   registration by setting `POSTIZ_DISABLE_REGISTRATION=true` in `.env` and
   restarting the stack.
6. In ClipFoundry Settings, choose **Gemini API** and enter your Gemini AI
   Studio key, or configure Ollama and choose **Local Gemma**. The key you
   previously entered in the browser’s optional Gemini field is not the core
   model setting; set it again in Model Settings. Gemini API usage may incur
   provider charges. Local Gemma requires Ollama and a downloaded model.
7. Reconnect social accounts and create/save the Postiz API key. OAuth callback
   URLs may need updating to match your new setup.

## Keep working with Git

After each change, inspect and commit it:

```sh
git status
git add <the-files-you-changed>
git commit -m "Describe the change"
git push
```

Generated media, downloaded models, dependency folders, local databases and
secrets stay out of commits by design. Install dependencies with Docker/npm
from the checked-in lockfiles as needed.

## Credentials and service notes

- Root `.env`: Postiz runtime secrets and optional social OAuth credentials;
  start from `.env.social.example`.
- Gemini key and selected model: saved locally by ClipFoundry under
  `product/output/.product/` after you configure Settings.
- Postiz database, connected social accounts and schedules: held in local
  Docker volumes. They do not move with a code-only Git clone.
- Google/YouTube OAuth app setup, Postiz provider app credentials, Upload-Post
  and other provider accounts are external to this repository. Restore their
  credentials securely and check each provider’s redirect URL and approval
  requirements.
- `openshorts/` is the OpenShorts MIT reference checkout; Postiz is AGPL-3.0.
  Preserve their license/notice files when redistributing or hosting the app.

# Clipn handoff

Read START-HERE-AFTER-RESET.md and PRODUCT.md first. Older docs call this ClipFoundry. Work in product/. Keep openshorts/ as the upstream reference and preserve license notices.

- Dashboard entry product/dashboard/src/App.jsx imports CompanyLanding.jsx. Keep the product demo video full-frame without decorative labels. Source logo and wordmark live in product/branding, deployed icon in product/dashboard/public/logo-clipn.png. Earlier design studies are in Git history.
- Root vercel.json targets the frontend. Verify the API and worker separately with compose.product.yml. A landing page loading alone does not establish that rendering or publishing works.
- Test a multi-clip job through completion and refresh. A previous six-clip run showed only one ready while clip 4 took roughly 36 minutes to reframe. Check worker logs, completed MP4s and API state before changing the UI. Never count placeholders as ready. Keep downloader debug payloads out of the UI.
- Check Schedule Week against Postiz using the same timezone. Noon in Asia/Kolkata is 06:30 UTC. Noon UTC shows as 17:30 in India. Verify the selected zone, stored instant and calendar display. Require actual post IDs before reporting success. Avoid live test posts without approval.
- These are historical reports and regression checks. Reproduce before assuming they remain open. Keep unrelated changes separate and never commit credentials or private runtime media.

# Twitch Panel extension: what it takes

From dev.twitch.tv/docs/extensions (overview, life-cycle, guidelines-and-policies, building, panel
guidelines), read 2026-12-07 via a research agent. Re-check before building.

## Build
- Panel type, 318 px wide; height setting 100-500 px. Support light and dark.
- A zip of plain HTML/CSS/JS. Twitch Extension Helper must be the first script.
- No inline scripts without nonce/hash, no iframes, no outside scripts or fonts (Google Fonts allowed).
- Every URL the page fetches goes on the allowlist in the developer console and in each submission.
- No backend service (EBS) needed for a read-only panel: poll a public JSON file.
  Choose "No configuration" for the configuration service.

## Submit
- Local test (HTTPS) -> hosted test -> review (stated as 8-14 days) -> release.
- Needs: name, summary, description, author name and email, support email, category, game category,
  100x100 logo, 300x200 discovery image, 1024x768 screenshot, privacy policy URL, terms URL.
  A walkthrough guide is strongly recommended.
- Released versions cannot be edited.
- No ads, no Twitch branding; links off Twitch must be marked.

## Not yet checked
- Developer account requirements (2FA, phone, affiliate).
- Monetization/Bits pages (not needed for a free panel; channel points are separate from extensions).

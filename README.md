# AI YouTube Studio — Daily News Shorts

This branch adds a source-attributed India + Global news production pipeline. It is separate from the older preview workflow and keeps the original repository intact.

## What the daily workflow does

- Fetches fresh stories from multiple India and international RSS publishers.
- Filters old stories, groups near-duplicates and ranks by freshness, topic relevance, source reliability, summary detail and publisher diversity.
- Uses GDELT to discover additional publisher coverage. This is source discovery, not independent proof that a claim is true.
- Fetches a publisher page's public meta description when an RSS item has no summary.
- Uses Gemini for source-grounded scriptwriting and hook selection when GEMINI_API_KEY is configured; otherwise uses conservative source-attributed narration.
- Produces separate India and Global videos, up to eight stories each.
- Uses Edge neural narration when the free online TTS endpoint is reachable; falls back to offline eSpeak.
- Adds phrase-timed burned-in subtitles, original motion graphics, category illustrations, optional licensed Wikimedia Commons imagery, a generated music bed, ducking and loudness normalization.
- Exports 1080x1920 H.264/AAC MP4s, thumbnails, metadata, source/illustration credits, voice-engine reports and quality reports.
- Runs technical MP4/caption/audio checks and one bounded technical repair pass.
- Optionally sends Telegram videos, uploads YouTube videos, reviews the complete MP4 with Gemini and collects YouTube Analytics feedback.

## Run it from Android

1. Open this repository on GitHub in your browser.
2. Open **Actions**.
3. Select **Daily verified news Shorts**.
4. Tap **Run workflow** and choose the branch containing this upgrade.
5. Leave Telegram and YouTube publishing disabled unless their secrets are configured.
6. Tap **Run workflow**.
7. Open the completed run. Download the artifacts named news-india-* and news-global-*.
8. Check each MP4, captions, quality-report.json, stories.json and editorial-review.json before publishing.

The scheduled run is configured for 03:30 UTC (09:00 India Standard Time) every day after this branch is merged into the default branch. Scheduled workflows do not run from an unmerged feature branch.

## Optional GitHub Actions secrets

Never put API keys, OAuth tokens or bot credentials in source files.

| Secret / variable | Purpose |
| --- | --- |
| GEMINI_API_KEY | Source-grounded scriptwriting and multimodal video review |
| GEMINI_MODEL | Optional Gemini model override |
| TELEGRAM_BOT_TOKEN | Telegram bot delivery |
| TELEGRAM_CHAT_ID | Telegram destination |
| YOUTUBE_CLIENT_ID | YouTube OAuth client |
| YOUTUBE_CLIENT_SECRET | YouTube OAuth client secret |
| YOUTUBE_REFRESH_TOKEN | OAuth refresh token with YouTube upload, YouTube read and YouTube Analytics read scopes |
| YOUTUBE_PRIVACY_STATUS | Optional repository variable: private, unlisted or public; defaults to private |

YouTube upload is an explicit manual workflow option and defaults to private. Analytics requires channel-owner OAuth permission. If credentials are absent, those integrations cannot be tested.

## Current honest limitations

This is a functioning first production pipeline, not yet a fully autonomous broadcast newsroom:

- RSS/GDELT coverage discovery does not replace human fact-checking or reading the full article. Single-source stories are labelled.
- AI scriptwriting and full-video review require a configured Gemini key. Without it, narration uses a source-extractive fallback and the review report says human review is required.
- Wikimedia Commons images are optional illustrations, not necessarily photos of the exact event. They are filtered for license, relevance and basic sharpness, with credits saved.
- The video uses original animated/zoomed editorial cards and available licensed illustrations; it does not yet have a dependable licensed breaking-news footage feed.
- The automatic repair pass handles selected technical issues. It cannot guarantee that an editorially weak story or unrelated image can always be repaired.
- YouTube analytics learns a preferred hook style after enough videos are available. It does not promise more views or monetization.
- Telegram, YouTube publishing, Gemini review and analytics remain unverified until the corresponding credentials are added and their workflow steps complete.

Do not publish developing or single-source reports without human review. Never present a Commons illustration as documentary evidence of the specific event.

## Outputs

Each region's artifact contains:
- news.mp4
- thumbnail.png
- captions.srt
- stories.json and metadata.json
- quality-report.json and probe.json
- editorial-review.json
- credits.json and voice-report.json
- analytics.json / strategy-memory.json when the analytics step runs

## Cost

The baseline uses GitHub-hosted Actions, FFmpeg, eSpeak fallback, Edge TTS when available, Wikimedia Commons and RSS/GDELT public endpoints. GitHub-hosted runner usage and external services are subject to their own free-tier limits and terms. Gemini and YouTube API usage is credential- and quota-dependent.

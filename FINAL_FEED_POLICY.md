# ViralScope feed policy (December 2026)

## Per-platform content balance

The Home and Trending feeds now use one shared selection policy for live discovery and PostgreSQL-backed results:

- Target at least 5 Reels/Shorts per platform.
- Target at least 5 standard videos per platform.
- Never show more than 10 Reels/Shorts per platform.
- Never show more than 10 standard videos per platform.
- The default feed request is 60 items, enough for YouTube, Instagram and Facebook to each contribute up to 10 Reels/Shorts and 10 standard videos.
- If a source does not return 5 eligible items of a type, the feed reports the actual available and selected counts in `feed_balance`; it does not invent records, reuse duplicates, or include stale items to fill a quota.

The same policy is applied after reading persisted rows, so navigating between Home and Trending does not bypass the quotas.

## Freshness and request timeout

- The default latest-content window remains 30 days (`VIRAL_VIDEO_MAX_AGE_DAYS`).
- SocialCrawl search results with no source upload timestamp remain explicitly marked as unknown-date; crawl time is never substituted.
- SocialCrawl requests run concurrently and provider execution is bounded to 110 seconds. The frontend request timeout is 120 seconds to allow provider discovery plus metadata enrichment to finish.

## Engagement and preview data

- YouTube views, likes and comments are taken from YouTube Data API `videos.list` statistics. If YouTube omits a counter (for example, because the creator disabled it), the UI correctly shows it as unavailable. The application does not fabricate engagement counts.
- Facebook/Instagram public search results do not guarantee public view/like/comment counters. Viral classification uses only source-reported counters.
- Thumbnail extraction uses the SocialCrawl response thumbnail and media metadata. If neither source provides a usable image or the platform blocks public metadata requests, the card retains the preview-unavailable placeholder rather than displaying an unrelated image.

## Validation performed

- Backend tests: 92 passed.
- Python compilation: passed.
- Docker Compose YAML parsing: passed.
- Frontend build and Docker image build: not run in this environment because frontend dependencies are not installed and Docker image build was not executed.

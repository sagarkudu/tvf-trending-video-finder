# Platform API setup

The application uses official APIs. A provider showing `configured` only means the required
environment variables are present; use **Sources → Test live connection** to verify that the
token, account, permissions and API access are actually accepted.

## YouTube Data API v3

1. Open https://console.cloud.google.com/
2. Create/select a Google Cloud project.
3. Enable **YouTube Data API v3** in APIs & Services → Library.
4. Create an API key in APIs & Services → Credentials.
5. Restrict the key to YouTube Data API v3. Keep it on the backend; never expose it to Next.js.
6. Set:

```env
YOUTUBE_API_KEY=your_google_api_key
YOUTUBE_REGION_CODE=IN
```

The implementation uses public Data API v3 endpoints (`search.list`, `videos.list` and the
most-popular chart where available). The default quota includes 100 `search.list` calls/day;
plan caching and refresh cadence accordingly. See
https://developers.google.com/youtube/data/getting-started and
https://developers.google.com/youtube/data/reference/rest/v3/search/list.

## Instagram Graph API (Facebook Login flow)

This provider uses the Instagram Graph API with **Facebook Login** and hashtag discovery.
It does not scrape Instagram or use the retired Instagram Basic Display API.

Prerequisites:
- An Instagram **Professional** account (Business or Creator).
- The Instagram account is linked to a Facebook Page.
- A Meta Developer app with the Instagram Graph API / Facebook Login products configured.
- The app user has the required Page access and the app has the required permissions.
- For Facebook Login, request `instagram_basic` and `pages_read_engagement`; access level/app review
  may be required before production users can authorize the app.

Set:

```env
INSTAGRAM_ACCESS_TOKEN=facebook_user_access_token
INSTAGRAM_USER_ID=numeric_instagram_professional_account_id
INSTAGRAM_HASHTAGS=viral,trending,reels
META_GRAPH_API_VERSION=v27.0
```

`INSTAGRAM_USER_ID` is the numeric Instagram Professional Account ID, not the `@username`.
The access token for this implementation is a Facebook User Access Token from the Facebook Login
flow, not an Instagram Basic Display token. Hashtag search is permission- and rate-limit-gated.
The hashtag endpoint does not expose every metric; missing view/like/share metrics must remain null.

Meta references:
- https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/
- https://developers.facebook.com/docs/instagram-platform/instagram-api/changelog/

## Facebook Page video discovery

This project is configured for **third-party Page discovery only**. It reads eligible video attachments from each configured Page's `/feed` edge. It is **not** global Facebook keyword/video search.

Prerequisites:
- A Meta app and a token accepted for the approved Page feed access flow.
- For third-party public Pages, Page Public Content Access approval (where required) and the access level/permissions Meta grants to the app.
- For Page-owned data, the token holder must have the relevant Page task and permissions. Meta documents additional restrictions for video-post reads.

Set:

```env
FACEBOOK_ACCESS_TOKEN=meta_access_token_with_approved_access
# Comma-separated third-party Page IDs approved for this app:
FACEBOOK_PUBLIC_PAGE_IDS=third_party_page_id_1,third_party_page_id_2
# Your own Page IDs are excluded from public discovery:
FACEBOOK_PAGE_ID=your_own_page_id
FACEBOOK_OWN_PAGE_IDS=your_own_page_id
META_GRAPH_API_VERSION=v27.0
```

The provider filters every ID found in `FACEBOOK_PAGE_ID` or `FACEBOOK_OWN_PAGE_IDS` out of the public target list. `FACEBOOK_PAGE_IDS` is retained only as a legacy alias for the third-party target list. The Page `/videos` edge is not used for reading; video attachments are collected from `/feed`. Meta's Page VideoReels edge is not readable, so this integration cannot enumerate Reels. App Review / Advanced Access may be required before public third-party Page content is returned.

Meta references:
- https://developers.facebook.com/docs/graph-api/reference/page/feed/
- https://developers.facebook.com/docs/graph-api/reference/page-post/

## Apply configuration

1. Keep your real `.env` file locally. Do not commit it or share it.
2. Add the credentials above to `.env`.
3. Rebuild services so Docker injects the new values:

```powershell
docker compose up -d --build backend worker scheduler
```

4. Check configured status:

```powershell
curl.exe http://localhost:8000/api/v1/providers/status
```

5. Test only the three platform providers:

```powershell
curl.exe "http://localhost:8000/api/v1/discover?providers=youtube,instagram,facebook&limit=10"
```

6. Open `http://localhost:3000/sources` and use **Test live connection**.

The dashboard only accepts known video URLs / API-identified video media. Generic articles,
Hacker News posts and product pages are excluded from the video gallery. A provider may return
zero results when the platform has no accessible videos, the token lacks permissions, or the
platform's API does not expose the requested content.


## Optional SocialCrawl discovery (Facebook + Instagram)

Set `SOCIALCRAWL_API_KEY` to enable native public-data discovery. The adapter uses the documented
`/v1/instagram/reels/trending`, `/v1/instagram/search/reels`, and
`/v1/instagram/search/popular` routes, plus `/v1/facebook/search/videos` with cursor paging.
Instagram therefore has a dedicated platform trending-Reels source. Facebook's documented API
has no global trending feed; Facebook results are ranked public video-search results, with Reels
identified from the returned media type/URL. Only verified video media is admitted. YouTube
continues to use the official YouTube Data API. Configure `SOCIALCRAWL_TIMEOUT=36`,
`SOCIALCRAWL_MAX_RESULTS=50`, and `SOCIALCRAWL_MAX_PAGES=3` optionally. The provider does not
bypass private-account, private-group, age, or country restrictions. A successful provider call
does not guarantee five results in every platform/type bucket; inspect provider diagnostics and
quota balance for actual supply.



## SocialCrawl Instagram, Facebook metrics and categories (Dec 11, 2026)

- Instagram Reels discovery uses the documented `reels/trending` and `search/reels` endpoints. Search pagination follows `pagination.next_cursor`.
- When `search/popular` returns `RESOURCE_NOT_FOUND`, the adapter falls back to `search/hashtag?hashtag=viral&type=top` and filters to actual video media; it does not treat photo posts as videos.
- Facebook `search/videos` requests `include=details` so the API can return views, likes, comments, duration and publish time. SocialCrawl charges an additional credit for each successfully enriched video.
- Instagram metrics are read from `post.engagement` (and supported aliases). Category uses SocialCrawl `computed.content_category` where present, otherwise a conservative caption/title classifier.
- Existing records are backfilled with a category and source-provided counters when later discovery returns them.
- Diagnostics now include extracted row counts and sanitized response key names to help distinguish empty API results from parser mismatches without logging captions, URLs or API keys.

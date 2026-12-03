# Platform video and Reels discovery setup

The application normalizes discovered public video links into the same video model. It does not bypass login, private-account settings, DRM, platform restrictions, or API access controls. A result may be a post/watch URL rather than a downloadable media file. Engagement metrics are only populated when returned by the relevant API.

## Supported platforms

| Platform | Discovery method | Credentials |
|---|---|---|
| YouTube | YouTube Data API v3; most-popular chart and keyword search | `YOUTUBE_API_KEY` |
| Instagram | Meta Graph API hashtag media for an eligible Professional account; public indexed Reels fallback | `INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_USER_ID`, app review/permissions |
| Facebook | Authorized Page API integration and public indexed Watch/Reel search | `FACEBOOK_ACCESS_TOKEN`, approved Page IDs/permissions for Graph API; indexed fallback requires no token |
| X (Twitter) | X API v2 recent search for posts containing videos; public indexed fallback | `X_BEARER_TOKEN` and an X API project/tier with recent-search access |
| Reddit | Reddit API/community video posts | Optional `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`; public endpoints may be rate-limited |
| Dailymotion | Dailymotion video search API where permitted; public indexed fallback | No additional setting in this build; if the API starts requiring an app key, use indexed fallback until configured |
| Vimeo | Vimeo video search API; public indexed fallback | `VIMEO_ACCESS_TOKEN` |
| Pinterest | Partner Pins search API when the app is allowlisted; public indexed fallback | `PINTEREST_ACCESS_TOKEN`, `pins:read`, approved app access; partner search is beta/allowlisted |
| LinkedIn | Publicly indexed LinkedIn video posts | No credential for indexed discovery. LinkedIn has no unrestricted global public video-search API for ordinary apps |

## Environment configuration

Copy `.env.example` to `.env` and fill the credentials you have. Do not commit `.env` or paste tokens into source code.

```dotenv
YOUTUBE_API_KEY=your_google_cloud_youtube_data_api_key
YOUTUBE_REGION_CODE=IN

INSTAGRAM_ACCESS_TOKEN=your_meta_graph_api_token
INSTAGRAM_USER_ID=your_instagram_professional_account_id
INSTAGRAM_HASHTAGS=viral,trending,reels
META_GRAPH_API_VERSION=v27.0

FACEBOOK_ACCESS_TOKEN=your_meta_page_or_user_token
FACEBOOK_PUBLIC_PAGE_IDS=approved_third_party_page_id_1,approved_third_party_page_id_2

REDDIT_CLIENT_ID=your_reddit_app_id
REDDIT_CLIENT_SECRET=your_reddit_app_secret

X_BEARER_TOKEN=your_x_api_bearer_token
VIMEO_ACCESS_TOKEN=your_vimeo_access_token
PINTEREST_ACCESS_TOKEN=your_pinterest_oauth_token
PINTEREST_COUNTRY_CODE=US
```

Restart/recreate the backend after changing environment variables. The application reads environment variables during startup.

## How to obtain credentials

### YouTube
1. Create/select a project in Google Cloud Console.
2. Enable **YouTube Data API v3**.
3. Create an API key and restrict it to the YouTube Data API and your backend IP where possible.
4. Set `YOUTUBE_API_KEY`. The default quota for `search.list` is limited; avoid frequent broad searches and use the existing cache.

### Instagram and Facebook
1. Create a Meta developer app and add the relevant Facebook Login/Instagram Graph API products.
2. Use an eligible Instagram Professional account (Business/Creator) and connect it to a Facebook Page as required by Meta's current onboarding.
3. Complete App Review/Advanced Access for the permissions required by the endpoints your app uses. Hashtag discovery is permission-gated and is not arbitrary global Reel search.
4. Set `INSTAGRAM_ACCESS_TOKEN` and `INSTAGRAM_USER_ID`. For Facebook, set a valid token and only Page IDs the app is permitted to read in `FACEBOOK_PUBLIC_PAGE_IDS`.
5. The Facebook indexed provider is separate and does not need Meta credentials; its coverage depends on search indexing. Meta's Page API does not provide a global trending-Reels endpoint.

### X (Twitter)
1. Create a developer project/app in the X Developer Portal.
2. Obtain a Bearer Token and confirm the plan/access level includes `GET /2/tweets/search/recent`.
3. Set `X_BEARER_TOKEN`. Without it, the provider falls back to publicly indexed X status links. API search results and media fields depend on the account's access tier.

### Reddit
1. Register a Reddit application (script or installed app, according to Reddit's current developer requirements).
2. Set the client ID and secret. The existing provider can use public JSON without OAuth, but rate limits and Reddit policy apply.
3. Use an accurate descriptive User-Agent in production and follow Reddit's API terms.

### Dailymotion
1. Test the public API integration in your environment. The provider attempts Dailymotion's public video search endpoint.
2. If Dailymotion requires app credentials or blocks the request, public search-index fallback is used when available.

### Vimeo
1. Create an app in the Vimeo Developer portal.
2. Generate an access token with the minimum read scopes needed for public video search.
3. Set `VIMEO_ACCESS_TOKEN`. Public search visibility is subject to Vimeo privacy settings and token permissions.

### Pinterest
1. Create and submit a Pinterest developer app for access.
2. Complete OAuth with `pins:read` and set `PINTEREST_ACCESS_TOKEN`.
3. The `search/partner/pins` endpoint is beta/allowlisted; a token alone does not guarantee access. If unavailable, the provider uses indexed public Pins.

### LinkedIn
LinkedIn's standard developer products do not expose unrestricted search across all public posts. The LinkedIn provider therefore searches only public LinkedIn video-post URLs indexed by search engines. Organization/member APIs are scoped to authorized identities and permissions; this build does not pretend they provide global trending discovery.

## Validate integrations

After starting the stack:

- `GET /api/v1/providers/status` — inspect each provider's enabled state, credential state, discovery method and limitations.
- `GET /api/v1/discover?providers=youtube,instagram,facebook,x,reddit,dailymotion,vimeo,pinterest,linkedin&limit=30` — test all platform providers.
- `GET /api/v1/discover?providers=x&limit=10&q=AI` — test one provider with a keyword.

A provider returning zero results is not proof of a code failure: the API may not grant the requested scope, the query may have no matching indexed videos, or the platform may rate-limit the app. Inspect the provider's `error_message` and backend logs.

## Important implementation boundaries

- Search-index fallback is best-effort and not a guaranteed real-time trending feed.
- YouTube Shorts and platform Reels are not consistently exposed as a distinct media type by every API. The UI detects known Reel/Short URL patterns and provider media metadata where available.
- This project discovers video pages and metadata; it does not download or rehost protected media.
- Do not scrape behind authentication, defeat rate limits, or download copyrighted content without authorization.

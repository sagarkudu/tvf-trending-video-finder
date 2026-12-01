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

This provider reads video attachments from the feed of Pages your app is authorized to access.
It is **not** global Facebook keyword/video search.

Prerequisites:
- A Facebook Page that you manage (for example, you have a Page task such as MANAGE or CREATE_CONTENT).
- A Meta app and a Page Access Token for that Page.
- Permissions: `pages_read_engagement` and `pages_read_user_content`.
- `pages_show_list` is commonly used to list Pages and obtain their Page IDs/tokens.
- For Pages you do not manage, Meta's Page Public Content Access feature is required.

Set:

```env
FACEBOOK_ACCESS_TOKEN=your_page_access_token
FACEBOOK_PAGE_ID=numeric_facebook_page_id
# Optional additional authorized Page IDs:
FACEBOOK_PAGE_IDS=page_id_1,page_id_2
META_GRAPH_API_VERSION=v27.0
```

Use a Page Access Token for the configured Page. The person granting access must have the required
Page task. Meta may require App Review / Advanced Access before users outside app roles can connect.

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

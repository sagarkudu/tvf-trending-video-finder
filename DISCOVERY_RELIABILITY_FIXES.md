# Discovery Reliability Fixes

## Changes
- Search/discovery provider calls now have per-provider deadlines so one blocked index cannot hold the entire request open.
- DuckDuckGo-backed Facebook and Instagram indexers use a short timeout and a bounded pass instead of retrying every query/user-agent combination.
- Facebook indexed search excludes configured own Page IDs (`FACEBOOK_OWN_PAGE_IDS`, falling back to `FACEBOOK_PAGE_ID`) when the ID appears in indexed result URL/title/snippet.
- Frontend API requests now fail with a visible timeout message instead of leaving Search in a permanent loading state.
- Homepage labels its 30-item view as a preview; Trending can show up to 50 items from the same discovery store.
- YouTube Shorts provider keeps its separate discovery pass and has an explicit bounded provider deadline.

## Important platform limitations
- YouTube Shorts are best-effort classified using YouTube Search API results and duration (<= 180 seconds); YouTube Data API has no dedicated public Shorts discovery endpoint.
- Instagram/Facebook global results are limited to publicly indexed content. Meta Graph APIs do not provide unrestricted global Reels discovery. These feeds must not be described as complete or real-time global rankings.
- Global Facebook search-index exclusion of an own Page is only deterministic when the Page ID is present in the indexed result URL/title/snippet. Page-name exclusion is not inferred automatically.

## Validation
- Backend Python compileall passed.
- Backend test suite: 73 passed.
- Frontend production build was not run because frontend dependencies are not installed in this environment.

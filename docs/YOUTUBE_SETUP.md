# Connecting YouTube (owner, one time)

## How the studio reaches YouTube (25 Dec 2026)
1. **Main route: our own free Google project** (`studio/youtube.py`): labels, thumbnails, titles, playlists, privacy,
   reading the channel, analytics and trends. Free: 100 uploads a day and 10,000 units a day for the rest.
2. **Film and Short uploads** use the same route once `data/settings.json` says `"youtube_direct_upload": true`. That is
   set after a real test: write `test` into `ops/YOUTUBE_CHECK` (a 5-second unlisted clip goes up, is checked and deleted).
3. **Spare route: Zapier's free plan** (100 tasks a month, secret `ZAPIER_MCP_URL`), only when our own key can't be used.
   The studio works without it.

Until 2 Nov 2026 YouTube locked every upload from an unaudited project as private; that is why Zapier was the main route.
Google ended that rule (developers.google.com/youtube/v3/revision_history), so **no audit is needed**.
The channel must be phone-verified on YouTube (videos over 15 minutes, custom thumbnails). To see what the key may do:
write `check` into `ops/YOUTUBE_CHECK` and read `ops/YOUTUBE_CHECK_RESULT`.

## Setting up our own project (done on 16 Dec 2026; part 4 again if the key is ever cancelled)

The studio needs 3 GitHub secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
Do this on a computer, signed in to the Google account that owns the channel. About 20 minutes. All free.

## 1. A Google Cloud project
1. Go to console.cloud.google.com, create a project (e.g. "Money Machines Studio").
2. APIs & Services -> Library: enable **YouTube Data API v3** and **YouTube Analytics API**.

## 2. The sign-in screen (Google Auth Platform / OAuth consent screen)
1. User type **External**. App name e.g. "Money Machines Studio", your email as support and developer contact.
2. Add yourself as a test user while setting up.
3. Then set the publishing status to **In production** ("Publish app"). In "Testing" the token stops working
   after 7 days. You don't need Google's app verification for this: when you sign in you'll see
   "Google hasn't verified this app" -> Advanced -> continue. Only you will ever use it.

## 3. The client
1. Clients (Credentials) -> Create OAuth client -> type **Web application**.
2. Authorised redirect URI: `https://developers.google.com/oauthplayground`
3. Copy the **Client ID** and **Client secret** -> GitHub secrets `YT_CLIENT_ID` and `YT_CLIENT_SECRET`.

## 4. The refresh token
1. Open developers.google.com/oauthplayground. Gear icon (top right) -> tick "Use your own OAuth credentials",
   paste the Client ID and secret.
2. In "Input your own scopes" paste both, separated by a space:
   `https://www.googleapis.com/auth/youtube https://www.googleapis.com/auth/yt-analytics.readonly`
3. Authorize APIs -> choose the channel's account (and the channel itself, if asked) -> allow.
4. "Exchange authorization code for tokens" -> copy the **Refresh token** -> GitHub secret `YT_REFRESH_TOKEN`.
   Never paste it anywhere else.

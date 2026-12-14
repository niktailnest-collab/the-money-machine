# Connecting YouTube (owner, one time)

## Now: uploads through Zapier (owner's choice, 14 Dec 2026)
Zapier's YouTube app is connected to the Money & Machines channel (connection "YouTube #2") and uploads through it
are not locked (tested: an unlisted test upload stayed unlisted, then was deleted). The studio reaches Zapier through
the owner's Zapier MCP server:
1. Open the Zapier MCP server settings (mcp.zapier.com -> your server) and find its connection / server URL for
   "other" MCP clients. It contains a secret key: treat it like a password.
2. Add it as GitHub secret `ZAPIER_MCP_URL` (if Zapier gives a separate token, also `ZAPIER_MCP_TOKEN`).
3. Run the workflow "Check the Zapier connection" (or push `ops/ZAPIER_CHECK`).
Each upload uses 2 Zapier calls (upload, then category/language/"altered or synthetic content" + going public).
Long films are big: Zapier can time out on large files; if a film fails, the studio says so and the film can be
uploaded by hand from the website (the Shorts are small and fine).
The channel must be phone-verified on YouTube: unverified channels can't upload videos over 15 minutes or set
custom thumbnails.

## Later: our own API project (after YouTube's audit)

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

## 5. YouTube's API audit (before any upload)
YouTube locks every video uploaded through an API project that hasn't passed its compliance audit as
**private, for good, with no appeal**. So the studio does not upload until the audit has passed
(`studio/upload.py` checks `"youtube_audit_passed": true` in `data/settings.json`).
- Form: support.google.com/youtube/contact/yt_api_form (YouTube API Services - Audit and Quota Extension).
- Describe it honestly: a private tool that uploads the owner's own original animated videos to the owner's own
  channel, sets thumbnails, and reads the channel's own analytics; no other users.
- When YouTube approves it, tell Claude (or set the flag) and uploads start.

Reading analytics doesn't need the audit, so the learning side works as soon as the 3 secrets are in.

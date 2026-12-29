# Fastroller Layout Community — 5-Minute Setup Guide

The **Fastroller Layout Community** runs on **$0/month free tiers** (Supabase Auth + Postgres + Cloudflare Pages / Vercel / GitHub Pages) with **zero passwords seen by Fastroller** and **zero controller lag** (lazy-loaded only when opened).

## 1. Create a Free Supabase Project
1. Go to https://supabase.com → **New project** (free tier).
2. Open **SQL Editor** → paste the entire contents of [`schema.sql`](schema.sql) → click **Run**.
3. Grab your **Project URL** from top-bar **`Connect`** or **Project Settings → Data API** (`https://<ref>.supabase.co`), and copy your **Publishable key** (`sb_publishable_...`) from **Project Settings → API Keys**:
   - *(NEVER ship a **Secret key** `sb_secret_...` or `service_role` key!)*

## 2. Enable Google Sign-In (OAuth 2.0 + PKCE)
1. In **Google Cloud Console** → **APIs & Services → Credentials → Create OAuth Client ID (Web application)**:
   - **Authorized redirect URI:** `https://<ref>.supabase.co/auth/v1/callback`
2. In **Supabase → Authentication → Providers → Google**:
   - Turn **ON**, paste your **Client ID** and **Client Secret**, and Save.
3. In **Supabase → Authentication → URL Configuration → Redirect URLs**, add:
   - `http://127.0.0.1:*/callback` *(used by Fastroller PC loopback sign-in)*
   - `http://localhost:*/callback`
   - Your deployed Web Hub URL (e.g. `https://fastroller-hub.pages.dev/**`)

## 3. Deploy the Web Hub (`community/hub/`)
1. Edit [`hub/config.js`](hub/config.js) with your `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
2. Deploy the `community/hub/` folder to **Cloudflare Pages**, **Vercel**, or **GitHub Pages** (it's pure static HTML/CSS/JS — zero build step!).

## 4. Connect Fastroller PC & Android
Create `%LOCALAPPDATA%\Fastroller\community_config.json` (or edit the defaults in `community_client.py` & `CommunityActivity.java` before rebuilding):

```json
{
  "supabase_url": "https://<ref>.supabase.co",
  "supabase_anon_key": "<your-public-anon-key>",
  "hub_url": "https://fastroller-hub.pages.dev"
}
```

## Security Guarantees
- **OAuth 2.0 + PKCE:** Fastroller never sees or stores Google passwords.
- **Persistent PC sessions:** Refresh tokens are encrypted with **Windows DPAPI** (`CryptProtectData`) — bound to your Windows user account, never plain text.
- **Row-Level Security (RLS):** Anyone can browse non-hidden layouts; only signed-in users can upload/like/report; only the original author can edit or delete their own layouts; emails are never exposed publicly.
- **Data-only layouts:** Both server (`CHECK` constraint ≤ 32 KB, 1–80 items) and clients strictly validate `.json` payloads before saving.

# Google sign-in and saved progress

Sign-in is optional. Without it the app works as before: progress lives in the browser session and can be downloaded as JSON. With it, each person signs in with their Google account, their progress is saved under their email address, and they can choose to save their API key to their account, encrypted, so they don't paste it on every visit.

You need four things: a Google OAuth client, a database, an encryption secret for saved keys, and the app's secrets. Allow about 20 minutes.

Polymath only asks Google for the person's name and email address (standard OpenID Connect sign-in). It cannot read anyone's Gmail.

## 1. Create a Google OAuth client

1. Open the Google Cloud Console (https://console.cloud.google.com) and create a project, for example `polymath`.
2. Open **Google Auth Platform** (called **APIs & Services → OAuth consent screen** in older versions of the console).
   - **Branding**: app name `Polymath`, your email as the support and developer contact.
   - **Audience**: choose **External**. While the app is in **Testing**, only the Google accounts you add under **Test users** can sign in, which suits a class demo. Add your own account and your teammates' and graders' accounts.
3. Open **Clients** → **Create client** → application type **Web application**.
4. Under **Authorized redirect URIs**, add both:
   - `https://<your-app-name>.streamlit.app/oauth2callback` (your deployed app's address plus `/oauth2callback`)
   - `http://localhost:8501/oauth2callback` (for running locally)
5. Create the client and copy the **Client ID** and **Client secret**.

## 2. Create a free database

Streamlit Community Cloud wipes local files when an app restarts, so saved progress needs a hosted database. Any Postgres database works; Supabase has a free tier.

1. Create a project at https://supabase.com and set a database password.
2. Click **Connect** and copy the **Session pooler** connection string (it works from Streamlit Cloud). It looks like
   `postgresql://postgres.<project>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres`.
3. Put your database password in place of `[YOUR-PASSWORD]`.

Polymath creates its two tables automatically on first use: `learner_state` for progress and `api_keys` for encrypted keys.

## 3. Add the secrets

On Streamlit Community Cloud: open your app → **Settings** → **Secrets**, and paste the following with your values. To run locally, put the same text in `.streamlit/secrets.toml`, which is excluded from git.

```toml
DATABASE_URL = "postgresql://postgres.<project>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres"
POLYMATH_ENCRYPTION_KEY = "<at least 32 random characters>"

[auth]
redirect_uri = "https://<your-app-name>.streamlit.app/oauth2callback"
cookie_secret = "<a long random string>"

[auth.google]
client_id = "<client id>.apps.googleusercontent.com"
client_secret = "<client secret>"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

- Generate the `cookie_secret` with `python -c "import secrets; print(secrets.token_hex(32))"`.
- Generate `POLYMATH_ENCRYPTION_KEY` the same way, as a different value: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep a private copy. If it is lost or changed, saved keys can no longer be decrypted and people have to paste and save their key again; their progress is not affected. Leave it out and the app simply doesn't offer to save keys.
- For local runs, set `redirect_uri` to `http://localhost:8501/oauth2callback`.
- **Do not** add `ANTHROPIC_API_KEY` here; visitors use their own key.

Save the secrets; the app restarts and shows **Sign in with Google** in the sidebar.

## How it behaves

- **Signed in, database set up**: progress is saved to the person's account automatically and loads on their next visit, on any device.
- **Signed in, no database**: sign-in works, but progress isn't kept between visits; the sidebar says so.
- **Not signed in**: progress stays in the browser session. On a hosted database, nothing is saved for visitors who are not signed in.
- **API keys**: a pasted key is used for that browser session only. A signed-in person can click **Save key to my account**: the app checks the key works, encrypts it and stores it in `api_keys`, and from then on uses it automatically on every visit and device. The sidebar shows only a hint such as `sk-ant-…a1b2`; the saved key is never sent back to the browser. **Delete saved key** removes it. Visitors who aren't signed in can't save keys.

## Privacy note

The database stores each signed-in learner's name, email address and Polymath progress, and the API keys people chose to save. Only the app owner can read it, through the Supabase dashboard. Delete a row there to remove someone's data.

Saved keys are encrypted with a key derived from `POLYMATH_ENCRYPTION_KEY` and the person's email address, so the database on its own is not enough to read them, and one account's saved key can't be decrypted for another. Whoever holds both the database and the secret, which is the app owner, could decrypt them. Tell users this, and keep both private.

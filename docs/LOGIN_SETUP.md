# Google sign-in and saved progress

Sign-in is optional. Without it the app works as before: progress lives in the browser session and can be downloaded as JSON. With it, each person signs in with their Google account and their progress is saved under their email address.

You need three things: a Google OAuth client, a database, and the app's secrets. Allow about 20 minutes.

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

Polymath creates its one table (`learner_state`) automatically on first use.

## 3. Add the secrets

On Streamlit Community Cloud: open your app → **Settings** → **Secrets**, and paste the following with your values. To run locally, put the same text in `.streamlit/secrets.toml`, which is excluded from git.

```toml
DATABASE_URL = "postgresql://postgres.<project>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres"

[auth]
redirect_uri = "https://<your-app-name>.streamlit.app/oauth2callback"
cookie_secret = "<a long random string>"

[auth.google]
client_id = "<client id>.apps.googleusercontent.com"
client_secret = "<client secret>"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

- Generate the `cookie_secret` with `python -c "import secrets; print(secrets.token_hex(32))"`.
- For local runs, set `redirect_uri` to `http://localhost:8501/oauth2callback`.
- **Do not** add `ANTHROPIC_API_KEY` here; visitors paste their own key.

Save the secrets; the app restarts and shows **Sign in with Google** in the sidebar.

## How it behaves

- **Signed in, database set up**: progress is saved to the person's account automatically and loads on their next visit, on any device.
- **Signed in, no database**: sign-in works, but progress isn't kept between visits; the sidebar says so.
- **Not signed in**: progress stays in the browser session. On a hosted database, nothing is saved for visitors who are not signed in.
- **API keys** are never saved, signed in or not.

## Privacy note

The database stores each signed-in learner's name, email address and Polymath progress. Only the app owner can read it, through the Supabase dashboard. Delete a row there to remove someone's data.

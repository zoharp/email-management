# Google setup — one time, about 10 minutes

The scan needs a Google "OAuth client" that belongs to you. It is free and private: in **Testing** mode only the
accounts you list can use it, and Google does not review the app.

1. Open https://console.cloud.google.com/ → create a project, e.g. **Orcanos Mail**.
2. **APIs & Services → Library** → enable **Gmail API**.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform):
   - User type: **Internal** if zoharp@orcanos.com is a Google Workspace account and you are its admin (simplest),
     otherwise **External** + **Testing**.
   - App name: Orcanos Mail · support email: yours.
   - Scopes: add `.../auth/gmail.readonly` only. (Write access is a later, separate step: `gmail.modify` and
     `gmail.compose`. **Never** `gmail.send`.)
   - Test users (External only): add your address.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** → type **Desktop app** → Create →
   **Download JSON**.
5. Save the file as `backend\secrets\client_secret.json` (the folder is git-ignored).
6. Run `scan.bat`. A browser opens: pick your account, allow **read** access. The token is saved in
   `backend\secrets\token_readonly.json`. Delete that file to sign out; revoke any time at
   https://myaccount.google.com/permissions.

What the scan does: lists 2026 conversations (not spam / trash / chats), reads each one, leaves out
newsletters, promotions, automatic notifications and repeats, and writes `backend\data\mail.db` plus
`backend\data\reports\insights-2026.md`. Nothing leaves your computer except the calls to Google.

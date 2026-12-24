# Security

## Report a problem

Please don't open a public issue. On GitHub, open the repo's **Security** tab and choose **Report a
vulnerability**. You should hear back within a week.

Each copy of this app runs in its owner's own Azure subscription, so a problem in one copy doesn't
affect another. Fixes land on `main`. To get one, update your copy from this repo and push.

## How the app is protected

- **Sign-in.** Every page needs a Microsoft Entra sign-in, except `/healthz` and the podcast link. The app
  also checks that the person is the owner, or someone the owner added as a reader.
- **The podcast link** holds a long secret, because podcast apps can't sign in. Anyone with the link
  can listen. If it leaks, make a new one in Settings, and the old link stops working at once.
- **No keys.** The app reaches Azure with managed identities. GitHub signs in with a short-lived token
  that only this repo's `main` branch can get. The two secrets the app makes for itself, for the podcast
  link and for web alerts, are in Key Vault.
- **Web pages are untrusted.** The app opens only public addresses, connects to the exact address it
  checked, follows `robots.txt`, and shows source text as plain text. Text from a page is passed to a model as
  data, behind Foundry's prompt shields. Ten pages with hidden instructions are part of the test set.
- **The browser** loads nothing from other sites. A strict content security policy enforces it.
- **Your questions** aren't written to logs or kept by Foundry, and talk mode stores no audio or transcript.

## What to know before you use it

- Everyone you add as a reader can see your editions. Only you can vote or change settings.
- Settings can export or delete everything the app holds about you.

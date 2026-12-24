# Sign-in: Microsoft Entra ID with no client secret

**Options.** App Service's built-in sign-in with Microsoft Entra ID or with GitHub, or sign-in code of our own.

**Pick.** Built-in sign-in with Entra. A managed identity stands in for the client secret. The first
deployment creates the app registration, and later ones reuse it.

**Why.** There is no secret to store or renew. Being signed in isn't enough: the app also checks that you're
the owner, or a reader the owner added. Only `/healthz` and the podcast link are open, because podcast apps
can't sign in. The link holds a long secret made from a key in Key Vault, and Settings can replace it.

**What would change it.** A tenant that blocks app registrations. Set `AUTH_CLIENT_ID` to one your
administrator made.

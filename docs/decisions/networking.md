# Networking: private only where it's needed

**Options.** Public endpoints that accept only identities, or private endpoints inside a virtual network.

**Pick.** Public by default. With `USE_PRIVATE_NETWORK` set to `true`, Storage and Key Vault are reached through
three private endpoints.

**Why.** In the first subscription, a policy turns off public access to every storage account, without
saying so. Private networking then works on Basic B1, but adds about $23.40 a month. `azd up` notices
the policy, switches private networking on and asks you to run it again, so nobody else pays for it
without a reason. Foundry stays public there, with key sign-in off, because the policy allows it.

**What would change it.** An exemption from the policy would save $23.40 a month. Set the value to `false`
and deploy again.

**A side effect.** With private networking, neither your computer nor GitHub can open the storage. Use the
app's Settings to export or delete data.

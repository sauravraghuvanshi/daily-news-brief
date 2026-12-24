# Regions

**Pick:** AI in Sweden Central, everything else in Central India. [Why](decisions/regions.md).

Checked on 24 December 2026 from a live subscription, with `python scripts/preflight.py --table`. "Quota left" is what
this subscription had free after the app was deployed, so your own numbers will differ.

| Part | Sweden Central | France Central | South India | Canada Central | East US 2 | West US 3 | Central India |
|---|---|---|---|---|---|---|---|
| gpt-6.2-sol | yes | yes | yes | yes | not offered | yes | not offered |
| gpt-6.1-sol | yes | yes | yes | yes | yes | yes | not offered |
| gpt-6.1-terra | yes | yes | yes | yes | not offered | yes | not offered |
| gpt-6-luna (Data Zone) | yes, 133 left | yes, 133 left | yes | no Data Zone | yes | yes | not offered |
| Microsoft-Decision-1.1 | yes | yes | yes | yes | yes | yes | not offered |
| text-embedding-3-small | yes | yes | yes | yes | yes | yes | not offered |
| gpt-live-1.2 | yes | yes | yes | yes | yes | yes | not offered |
| gpt-transcribe | yes, all used by this app | yes | yes | yes | yes | yes | not offered |
| MAI-Voice-2.1 | yes | yes | no | yes | yes | yes | yes |
| Azure HD voices | yes | yes | no | yes | yes | no | yes |
| App Service, Linux B1 | yes | yes | yes | yes | yes | yes | yes |

- **France Central** is the first fallback. It has everything Sweden Central has.
- **South India** has every model, but no recorded voices. An all-India setup would need a second AI resource in
  Central India just for the voices.
- **Quota is shared by every app in a subscription.** A second copy in the same subscription needs its own share. If
  the check says there isn't enough, lower `capacity` in `config/models.yaml`, or ask for more in the Azure portal.

Voices aren't in Azure's list of models. Their rows come from Microsoft's voice pages, and the ones the app uses were
proved with real recordings in Sweden Central.

**To check again:** run the command above, or start the **preflight** workflow on GitHub for one region.

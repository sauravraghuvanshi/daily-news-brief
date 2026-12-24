# What it costs

All prices are in US dollars, from the Azure Retail Prices API on 23 December 2026. The AI lines are measured from real
editions, not guessed.

| | A month |
|---|---|
| The app and its parts, before it does anything | $15.64 |
| AI for 26 editions and four weekly checks | about $29 |
| **Total** | **about $45** |
| Private networking, only where a policy needs it | $23.40 |
| **Total with private networking** | **about $68** |
| Microsoft Defender for Cloud, only where your subscription has it switched on | $30.38 |
| **Total with both** | **about $98** |
| Talk mode and questions | what's left, up to your monthly limit |

## The app and its parts

| Item | How it's worked out | A month |
|---|---|---|
| Web app, Basic B1, Linux, Central India | $0.018 an hour | $13.14 |
| Logs and alerts | Three log alerts at $0.50, one health alert, and logs under the free 5 GB | $2.00 |
| Storage and Key Vault | Under 2 GB, a few thousand requests a day | $0.50 |
| Private networking | Three private endpoints at $0.01 an hour, three DNS zones at $0.50 | $23.40 |
| Microsoft Defender for Cloud | An hour: $0.0209 for the web app, $0.0204 for storage, $0.0003 for keys | $30.38 |

Defender for Cloud is switched on for a whole subscription, and company subscriptions often have it. `azd up` tells you if
yours does. The rates above come from the first subscription's bill. Defender also has a price for watching AI, which
would be about 25 cents an edition, but it hasn't appeared on that bill.

## The AI in one edition

| Step | Model | One edition |
|---|---|---|
| Search the web, seven searches at most | gpt-6.1-sol, plus $0.007 a search | $0.35 |
| Choose and write | gpt-6.2-sol | $0.32 |
| Record 6 to 8 minutes | Azure HD voices, $22 per million characters | $0.18 |
| Write the script | gpt-6.2-sol | $0.13 |
| Listen back | gpt-transcribe, $0.27 an hour | $0.05 |
| Second reader | gpt-6.1-terra | $0.04 |
| Sort about 700 items | gpt-6-luna | $0.02 |
| Markets and stocks to watch | gpt-6.1-terra, gpt-6-luna | $0.02 |
| Check about 150 claims and lines | Microsoft-Decision-1.1 | under $0.01 |
| **Total** | | **about $1.10** |

A morning when recordings fail their check and are made again can cost about 20 cents more. The news test set, which runs
when a prompt or model changes, costs about 20 cents a run.

## Talk mode and questions

Live voice costs 5 cents a minute, plus 2 to 5 cents for each question it looks up. Ten minutes on each of 22 mornings
would be $11, plus the answers.

The app keeps its own costs under your monthly limit, $75 unless you change it. It sets aside enough for the editions
still to come, and talk mode and questions use only what's left: about $7 a month with private networking, and about $30
without. If you want more, raise the limit in **Settings**. The brief itself is never cut for this. Defender for Cloud comes
on top, because the app can't turn it off.

## Making it cheaper

| Change | Saves about |
|---|---|
| Turn off private networking, if your policy allows public storage | $23 a month |
| Turn off Defender for this app's storage account, if your organisation agrees | $10 a month |
| Search with gpt-6.1-terra. It missed more stories about China's labs in our test | $4 a month |
| Fewer stories, or fewer days | $1 for each edition |

## Keep this true

The app shows this month's cost in **About this brief**, from `config/prices.yaml`. Azure's bill is always the truth. When
a price changes, update that file and its date.

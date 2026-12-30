# What it costs

All prices are in US dollars, from the Azure Retail Prices API on 23 December 2026. The AI lines are the average of six
editions from 25 to 30 December, not guesses.

| | A month |
|---|---|
| The app and its parts, before it does anything | $15.64 |
| AI for 22 briefs, and each week a review, a check and a list of reads | about $25 |
| **Total** | **about $41** |
| Private networking, only where a policy needs it | $23.40 |
| **Total with private networking** | **about $64** |
| Microsoft Defender for Cloud, only where your subscription has it switched on | $30.38 |
| **Total with both** | **about $95** |
| Talk mode, questions and podcasts of reads | what's left, up to your monthly limit |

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
| Choose and write | gpt-6.2-sol | $0.29 |
| Search the web, seven searches at most | gpt-6.1-sol, plus $0.007 a search | $0.25 |
| Record 6 to 8 minutes | Azure HD voices, $22 per million characters | $0.16 |
| Write the script | gpt-6.2-sol | $0.13 |
| Listen back | gpt-transcribe, $0.27 an hour | $0.03 |
| Second reader | gpt-6.1-terra | $0.03 |
| Markets and stocks to watch | gpt-6.1-terra, gpt-6-luna | $0.03 |
| Sort about 700 items | gpt-6-luna | $0.02 |
| Check about 150 claims and lines | Microsoft-Decision-1.1 | under $0.01 |
| **Total** | | **about $0.95** |

The weekly review is shorter, and costs about 65 cents. A morning when recordings fail their check and are made again can
cost about 20 cents more. The news test set, which runs when a prompt or model changes, costs about 30 cents a run.

## Weekly reads

| Step | Model | Cost |
|---|---|---|
| Look for letters, speeches and outlooks, three searches a week | gpt-6.1-sol | $0.21 |
| Read about 30 pieces, and sum up twenty | gpt-6.1-terra | $0.17 |
| Choose from about 550 | gpt-6.1-sol | $0.12 |
| **A week's list** | | **about $0.50** |
| **A podcast of one read**, only when you ask for it | gpt-6.2-sol, Azure HD voices, gpt-transcribe | **about $0.12** |

## Talk mode, questions and podcasts of reads

Live voice costs 5 cents a minute, plus 2 to 5 cents for each question it looks up. Ten minutes on each of 22 mornings
would be $11, plus the answers.

The app keeps its own costs under your monthly limit, $75 unless you change it. It sets aside enough for the editions
still to come, and these extras use only what's left: about $10 a month with private networking, and about $34
without. If you want more, raise the limit in **Settings**. The brief itself is never cut for this. Defender for Cloud comes
on top, because the app can't turn it off.

## Making it cheaper

| Change | Saves about |
|---|---|
| Turn off private networking, if your policy allows public storage | $23 a month |
| Turn off Defender for this app's storage account, if your organisation agrees | $15 a month |
| Search with gpt-6.1-terra. It missed more stories about China's labs in our test | $4 a month |
| Fewer stories, or fewer days | 95 cents for each edition |

## Keep this true

The app shows this month's cost in **About this brief**, from `config/prices.yaml`. Azure's bill is always the truth. When
a price changes, update that file and its date.

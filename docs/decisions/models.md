# Models: one for each job, with a backup

**Pick.** `config/models.yaml` is the only place model names appear.

| Job | Model | Why |
|---|---|---|
| Sort hundreds of items | gpt-6-luna | Cheapest that sorted well: about 1 cent an edition |
| Search the web | gpt-6.1-sol | In a side-by-side test, gpt-6.1-terra cost half as much a search but missed stories about China's labs, and gpt-6-luna found almost nothing |
| Choose, write, and script the podcast | gpt-6.2-sol | Best writing of the four. It works as an agent, although its published details say it doesn't |
| Check a claim | Microsoft-Decision-1.1 | Fast, cheap, and built for yes or no. See [Fact checks](fact-checks.md) |
| Second reader | gpt-6.1-terra | A different model from the writer, so it doesn't share the same habits |
| Compare stories | text-embedding-3-small | About a twentieth of a cent an edition |
| Turn audio back into text | gpt-transcribe | To check each recording against its script |

**Problems found.** Another app in the first subscription used all the Global quota for gpt-6-luna, so it's
deployed in the Data Zone instead. A deployment name can't include the word "Microsoft". The embedding and
transcription models don't answer on the project's address, only on the resource's own.

**What would change it.** A retirement date inside 60 days, which the app shows in About this brief, or
a better result in the news test set.

# Data: Table Storage and private Blob Storage

**Options.** Table Storage, Azure Cosmos DB serverless, or PostgreSQL. For audio, send files through the
app, or give out short-lived links to Blob Storage.

**Pick.** Table Storage for stories, votes, source health, alerts and costs. Blob Storage for editions,
audio, the profile and the steps of a run. Audio goes through the app.

**Why.** One reader makes about ten stories a day, so a database would cost more than it helps. One storage
account holds everything, and it can't be read from outside. Podcast apps ask for a file in pieces, and a
short-lived link can run out halfway through. The app answers those requests itself, and that was tested.

**What would change it.** Many readers in one copy, or searching years of stories by meaning.

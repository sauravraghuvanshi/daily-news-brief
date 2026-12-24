# Agents: seven prompts in Foundry, called by plain Python

**Options.** Microsoft Agent Framework, hosted agents, or prompt agents called from ordinary code.

**Pick.** Seven prompt agents in Foundry: Setup guide, Scout, Editor, Checker, Scriptwriter, Answerer
and Taste analyst. Plain Python runs the steps between them.

**Why.** The steps are fixed, so a framework would add code instead of removing it. Agents choose, write and
explain. Fetching, dates, numbers, limits and duplicates are code, which gives the same answer every time.
The prompts live in the repo as Markdown. Publishing makes a new version only when something changed, and
each release of the app names the exact versions it uses, so going back restores the old prompts too.

**Problems found.** A call to an agent can't choose its own answer format or effort, so both are part of
the agent's version. The live voice model has no agent, so its prompt is sent with each session.

**Foundry's own tracing is off.** Linking the project to Application Insights copied every question and article into
the logs, and there is no setting to leave them out. So the app traces each step itself: the model, version, tokens,
searches, cost and time, and never the words. Every call also asks Foundry not to keep the exchange.

**What would change it.** Steps that need to branch in ways the code can't foresee.

# Web app: App Service Basic B1, with React pages

**Options.** App Service Basic B1 or Premium P0v3. Python code or a container. React with Vite, or pages
built by the server.

**Pick.** One B1 instance in Central India running Python 3.14 as code. React and TypeScript pages, built in
the pipeline and served by the same app.

**Why.** B1 costs $13.14 a month, and P0v3 costs 4.6 times as much. An edition runs as its own process
and peaks well inside B1's 1.75 GB, because each source is read, cut down and let go. A container would
add a registry to pay for and look after. React is there for the player, which keeps playing while you
move between screens, and works offline.

**What would change it.** Memory over 1.4 GB during a run, or pages that slow down while an edition
builds. Then move to P0v3 by changing `sku` in `infra/modules/web.bicep`.

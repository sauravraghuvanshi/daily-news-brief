# Regions: AI in Sweden Central, everything else in Central India

**Options.** Sweden Central, France Central, South India, Canada Central, East US 2 or West US 3 for AI. The
[live check](../regions.md) compares them.

**Pick.** One Foundry resource in Sweden Central. The app, storage, keys and logs in Central India.

**Why.** Sweden Central has every model and both voice families in one place, so one AI resource is enough. South
India has the models but not the recorded voices, so it would need a second resource. Central India has
none of the models. Talk mode is the only part where distance matters: from India, ten of ten test
answers started within 1.0 to 1.4 seconds.

**What would change it.** Recorded voices in South India, or answers slower than 1.5 seconds on a phone.
`scripts/preflight.py` tries the regions in order, so another copy may get a different one.

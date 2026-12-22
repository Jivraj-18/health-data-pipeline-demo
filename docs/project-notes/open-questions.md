# Open questions

Questions to settle with a real organization before building this for its own
systems.

| Question | Why it matters | Status |
|---|---|---|
| Do the tables have a reliable `updated_at`? | It decides how we find changes. | Open |
| Do rows ever get deleted? | If so, we need another way to notice it. | Open |
| Where do the databases run: in Azure, or on your own network? | It decides whether a connector has to be installed. | Open |
| How fresh must the data be: minutes, hours or daily? | It drives the cost and the choice of tool. | Open |
| Are you standardizing on Microsoft Fabric? | If so, Fabric Data Factory may suit you better. | Open |
| Who reviews suggested matches, and how quickly? | Claims stay unlinked until someone decides. | Open |

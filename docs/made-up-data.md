# The made-up data

Every person, visit and claim is invented. The data covers 90 days, from
September 23 to December 21, 2026. It includes a few deliberate problems,
because real data has them too and the pipeline has to handle them.

| | Hospital system | Insurance system |
|---|---|---|
| **People** | 1,980 patients | 1,480 members |
| **In both systems** | 980 | the same 980 |
| **Only in this system** | 1,000 | 500 |
| **Activity** | 5,000 visits to 6 hospitals | 2,797 claims on 3 plans |
| **Hard to match** | 40 people whose insurer uses a nickname, and 5 pairs of twins | 30 people with a different ZIP code |
| **Deliberate errors** | 2 visits that end before they begin | 5 duplicate claims, 3 with no member, 3 with a member who doesn't exist, and 2 with a negative amount |

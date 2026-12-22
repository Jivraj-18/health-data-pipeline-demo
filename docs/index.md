# Orvendale Health data pipeline demo

Orvendale Health runs **hospitals** and also sells **health insurance**. Each
business has its own system, and the two don't talk to each other.

```mermaid
flowchart TB
  subgraph IS["INSURANCE SYSTEM"]
    IQ["Who is covered,<br/>and what did we pay?"]
  end
  subgraph HS["HOSPITAL SYSTEM"]
    HQ["Who came in,<br/>when, and why?"]
  end
```

So nobody can answer a simple question: **what do our members' pneumonia stays
cost us?** The hospital knows about the pneumonia. The insurer knows the cost.

This demo copies both systems into Snowflake, a cloud data platform, and links
them so that the question can be answered.

1. [The hospital system](sources/hospital-system.md)
2. [The insurance system](sources/insurance-system.md)
3. [The made-up data](made-up-data.md)
4. [Copying the data out](ingestion.md)
5. [Loading it into Snowflake](bronze.md)
6. [Cleaning and matching it](silver.md)
7. [How we link them](linking.md)
8. [The answer](gold.md)

!!! note "Everything here is fictional"
    Orvendale Health is an invented health system. It is not affiliated with
    any real organization, and the demo never uses real patient data.

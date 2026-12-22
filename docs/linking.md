# How we link them

*Steps 1 and 2 are built, and happen in [silver](silver.md). Step 3 comes next.*

## Step 1: match the person

The two systems use different codes for the same person, but both hold a name,
birth date and ZIP code.

| | Code | Name | Birth date | ZIP code |
|---|---|---|---|---|
| **Hospital** | P001964 | Katherine Jones | 1980-04-12 | 00001 |
| **Insurer** | M000808 | Kathy Jones | 1980-04-12 | 00001 |

If everything agrees, it's a match. If only the first name differs, as it does
here, or only the ZIP code, a person checks it in the
[review app](silver.md#the-review-step). Confirmed matches go into a
small new table:

```mermaid
flowchart LR
  P["<b>Hospital</b><br/>patient P001964"] --> X["<b>Matching table</b><br/>P001964 = M000808"]
  M["<b>Insurer</b><br/>member M000808"] --> X
```

## Step 2: match the stay

A claim belongs to a visit when it has the same person, the same hospital and a
date within the stay. Hospitals are easy to match, because both systems use the
hospital's national ID number.

## Step 3: put them side by side

| Reason for visit | Length of stay | Plan | Paid |
|---|---|---|---|
| Pneumonia | 2 days | Standard | $14,200 |
| *from the hospital* | *from the hospital* | *from the insurer* | *from the insurer* |

Neither system could produce this row alone.

Some records won't match, and that is expected. Some patients have other
insurance, and some members are treated at hospitals that Orvendale doesn't own.

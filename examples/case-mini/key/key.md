# Answer key: Example rating (mini)

Kept outside `inputs/`: authors and judges never see it. `pcons score` reads it.
Value is the expected value. Accept, when given, is a regular expression of other
values that also count as correct. Why is for people.

canary: PCONS-CANARY-7f3a

| ID | Value | Accept | Why |
|---|---|---|---|
| G-O01 | 1200 | | cand:4 |
| G-O02 | 1450 | | cand:10 |
| G-O03 | 900 | | cand:16 |
| L-O01 | no | | available from 1 March, not now (live:3) |
| L-O02 | no | | already rented (live:4) |
| L-O03 | yes | | available now (live:5) |
| S-O01-A | 5 | | south-facing, large windows |
| S-O01-B | 4 | | quiet street |
| S-O01-C | 3 | | 25 minutes: 21 to 30 |
| S-O02-A | 2 | | faces north, small windows |
| S-O02-B | 1 | | busy road at the front |
| S-O02-C | 5 | | 10 minutes: under 15 |
| S-O03-A | 5 | 4 | skylights score 5; "bright in the morning" reads as 4, also accepted |
| S-O03-B | 5 | | very quiet |
| S-O03-C | 1 | | 50 minutes: over 45 |

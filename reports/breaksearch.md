# Break-point search (binary search over difficulty 1-5, fresh probe tasks)

| model | family | break-point | probed bins (correct/n) |
|---|---|---|---|
| claude-haiku-5-5 | counting | >5 | d5: 20/20 |
| claude-haiku-5-5 | spatial | >5 | d5: 20/20 |
| claude-haiku-5-5 | chart | >5 | d5: 20/20 |
| claude-haiku-5-5 | gauge | >5 | d5: 20/20 |
| claude-haiku-5-5 | text | >5 | d5: 20/20 |
| claude-haiku-5-5 | binding | >5 | d5: 20/20 |
| claude-haiku-5-5 | spotdiff | >5 | d5: 16/20 |
| claude-haiku-5-5 | grid | >5 | d5: 20/20 |
| claude-sonnet-5-5 | counting | >5 | d5: 20/20 |
| claude-sonnet-5-5 | spatial | >5 | d5: 20/20 |
| claude-sonnet-5-5 | chart | >5 | d5: 20/20 |
| claude-sonnet-5-5 | gauge | >5 | d5: 20/20 |
| claude-sonnet-5-5 | text | >5 | d5: 20/20 |
| claude-sonnet-5-5 | binding | >5 | d5: 20/20 |
| claude-sonnet-5-5 | spotdiff | >5 | d5: 17/20 |
| claude-sonnet-5-5 | grid | >5 | d5: 20/20 |

| model | family | break-point | probed bins (correct/n) |
|---|---|---|---|
| random | counting | 1 | d1: 0/20, d2: 2/20, d3: 1/20, d5: 0/20 |
| random | spatial | 1 | d1: 8/20, d2: 4/20, d3: 9/20, d5: 9/20 |
| random | chart | 1 | d1: 2/20, d2: 1/20, d3: 4/20, d5: 2/20 |
| random | gauge | 1 | d1: 0/20, d2: 3/20, d3: 2/20, d5: 2/20 |
| random | text | 1 | d1: 4/20, d2: 2/20, d3: 2/20, d5: 1/20 |
| random | binding | 1 | d1: 2/20, d2: 1/20, d3: 6/20, d5: 6/20 |
| random | spotdiff | 1 | d1: 7/20, d2: 7/20, d3: 9/20, d5: 6/20 |
| random | grid | 1 | d1: 0/20, d2: 0/20, d3: 2/20, d5: 1/20 |

Break-point = first dial setting with accuracy below 50% (k=20 fresh probe tasks per bin, probe seed 9042, no overlap with seed42). ">5" = no break inside the dial. Finding: the dial breaks the random baseline at d1 and lowers the small local model (qwen 74% at d1 to 58% at d5 on seed42), but Claude Haiku and Sonnet stay at or above 80% on every d5 probe, so the dial does not yet reach their break-point.

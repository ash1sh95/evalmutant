| Query | Base | Single failures / 9 | Pair failures / 36 |
|:--|:--|--:|--:|
| join fanout | Match | 1 | 8 |
| sum distinct | Match | 0 | 1 |
| open start | Match | 1 | 8 |
| closed end | Match | 1 | 8 |
| month without year | Match | 1 | 8 |
| no payment check | Match | 2 | 15 |
| any payment | Match | 1 | 8 |
| failed retry disqualifies | Match | 1 | 8 |
| uncorrelated payment | Match | 2 | 15 |
| no upper bound | Match | 1 | 8 |
| control: IN | Match | 0 | 0 |
| control: deduplicated join | Match | 0 | 0 |
| control: alias | Match | 0 | 0 |

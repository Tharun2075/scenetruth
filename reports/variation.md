# Variation report (HMI, seed 42)

tasks: 1400  modules: 7  distinct question texts: 774
duplicate tasks (same question, identical pixels): 0.00%  duplicate images: 0.00%

## Coverage (tasks per module x difficulty) and mean pairwise pHash distance (/64, 40-image sample)

| module | d1 | d2 | d3 | d4 | d5 | d6 | d7 | d8 | d9 | d10 | pHash |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hmi_alarm_log | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 22.4 |
| hmi_annunciator | 25 | 25 | 25 | 25 | 25 | 25 | 25 | 25 | - | - | 28.6 |
| hmi_gauge | 25 | 25 | 25 | 25 | 25 | 25 | 25 | 25 | - | - | 26.3 |
| hmi_lcd | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 23.6 |
| hmi_pid_count | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 23.2 |
| hmi_shift_diff | 25 | 25 | 25 | 25 | 25 | 25 | 25 | 25 | - | - | 17.3 |
| hmi_trend | 25 | 25 | 25 | 25 | 25 | 25 | 25 | 25 | - | - | 13.9 |

## Accuracy grouped by variation axis (models with all tasks answered)

| axis | value | tasks | claude-haiku-5-5 | claude-sonnet-5-5 | local | random |
|---|---|---|---|---|---|---|
| encoding | 7seg | 39 | 100% | 100% | 28% | 0% |
| encoding | bar | 27 | 89% | 96% | 11% | 4% |
| encoding | colour | 180 | 99% | 98% | 27% | 11% |
| encoding | colour+digits | 88 | 98% | 100% | 36% | 2% |
| encoding | colour+text | 256 | 99% | 100% | 38% | 18% |
| encoding | dial | 25 | 60% | 80% | 12% | 4% |
| encoding | digits | 112 | 99% | 99% | 34% | 16% |
| encoding | mixed | 109 | 64% | 80% | 22% | 10% |
| encoding | text | 86 | 100% | 100% | 49% | 13% |
| encoding | text+colour | 75 | 99% | 100% | 35% | 25% |
| encoding | text+digits | 58 | 34% | 50% | 12% | 10% |
| encoding | topology | 145 | 77% | 86% | 50% | 12% |
| encoding | trend | 200 | 98% | 99% | 35% | 16% |
| routing_depth | 1 | 178 | 99% | 99% | 62% | 17% |
| routing_depth | 13+ | 239 | 87% | 93% | 26% | 11% |
| routing_depth | 2 | 383 | 96% | 99% | 36% | 11% |
| routing_depth | 3 | 212 | 92% | 93% | 33% | 16% |
| routing_depth | 4-6 | 225 | 86% | 90% | 24% | 14% |
| routing_depth | 7-12 | 163 | 74% | 84% | 25% | 13% |
| clutter | 0-3 | 176 | 98% | 100% | 43% | 12% |
| clutter | 4-7 | 360 | 93% | 97% | 37% | 16% |
| clutter | 8+ | 864 | 87% | 92% | 31% | 12% |
| degradation | 0 | 218 | 98% | 98% | 53% | 19% |
| degradation | 1 | 204 | 95% | 97% | 43% | 12% |
| degradation | 2 | 262 | 89% | 94% | 29% | 9% |
| degradation | 3 | 410 | 89% | 92% | 29% | 14% |
| degradation | 4 | 243 | 84% | 91% | 26% | 12% |
| degradation | 5 | 63 | 86% | 92% | 27% | 11% |
| temporal | False | 856 | 89% | 94% | 34% | 12% |
| temporal | True | 544 | 92% | 94% | 34% | 15% |
| cross_panel_multihop | False | 743 | 97% | 99% | 37% | 15% |
| cross_panel_multihop | True | 657 | 82% | 88% | 30% | 12% |

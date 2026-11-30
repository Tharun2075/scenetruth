# SceneTruth final eval (B28): out/b21-seed42, 1400 tasks, d1-d14

Same harness, prompt and parser for every model; temperature 0. Accuracy = correct / (ok + unparsed); unparsed counts wrong, skipped (spend cap) is excluded. CI = Wilson 95%. Break-point = first difficulty with accuracy < 50% ('-' = never). $/1000 reads = mean billed cost per live call x 1000 (local = 0). Latency = median of live calls.

Overall accuracy depends on the mix: Opus and the 700-subset runs hold 424 d11-d14 items (61%), the full runs 400/1400 (29%); compare the d1-d10 and d11-d14 columns across models. Flash answered every d1-d10 item of the 700 but only part of d11-d14 (cap), so its d11-d14 cell misses part of pid_count/shift_diff/trend.

| model | n | accuracy | 95% CI | d1-d10 | d11-d14 | $/1000 reads | median latency | note |
|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 700 | **84.4%** | 81.6%-86.9% | 94.9% | 77.6% | 20.83 | 6.8s | weighted 700: all 424 d11-d14 + stratified 276 d1-d10 |
| claude-sonnet-5-5 | 1400 | **84.5%** | 82.5%-86.3% | 92.2% | 66.7% | 7.19 | 3.5s |  |
| claude-haiku-5-5 | 1400 | **73.6%** | 71.3%-75.9% | 87.3% | 42.2% | 0.59 | 3.3s |  |
| gemini-3.8-flash | 486 | **75.5%** | 71.5%-79.1% | 95.5% | 58.9% | 12.66 | 17.0s | PARTIAL: Vertex INR cap hit; answered subset of the 700; 214 skipped |
| gemini-3.1-pro-preview | 82 | **63.4%** | 52.6%-73.0% | - | 63.4% | 50.39 | 50.5s | PARTIAL: Vertex INR cap hit; answered subset of d11-d14; 342 skipped |
| moonshotai.kimi-k2.5 | 1400 | **62.6%** | 60.0%-65.1% | 77.8% | 27.6% | 3.09 | 4.8s |  |
| qwen.qwen3-vl-235b-a22b | 1400 | **47.9%** | 45.3%-50.5% | 64.7% | 9.4% | 3.11 | 9.4s |  |
| mistral.mistral-large-3-675b-instruct | 1400 | **38.4%** | 35.8%-40.9% | 48.6% | 14.9% | 0.73 | 2.3s |  |
| google.gemma-3-27b-it | 1400 | **32.6%** | 30.2%-35.1% | 42.7% | 9.4% | 0.19 | 3.3s |  |
| gemma-4-31b-it-4bit | 280 | **55.0%** | 49.1%-60.7% | 67.9% | 25.0% | 0 (local) | 14.8s | PARTIAL: local 4-bit, stratified 280 of 1400 (14-25 s/task, too slow for all) |
| Qwen2.5-VL-3B-Instruct-4bit | 1400 | **26.4%** | 24.1%-28.7% | 34.3% | 8.0% | 0 (local) | 0.5s |  |
| gpt-oss-120b-maas | 700 | **11.6%** | 9.4%-14.2% | 17.4% | 7.8% | 0.10 | 1.3s | TEXT-ONLY baseline (no image), same 700 as Opus |

## Per-module accuracy at d14 (n in brackets)

| model | alarm_log | annunciator | gauge | lcd | pid_count | shift_diff | trend |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 100.0% (14) | 31.2% (16) | 50.0% (16) | 71.4% (14) | 71.4% (14) | 87.5% (16) | 50.0% (16) |
| claude-sonnet-5-5 | 92.9% (14) | 18.8% (16) | 43.8% (16) | 71.4% (14) | 64.3% (14) | 62.5% (16) | 37.5% (16) |
| claude-haiku-5-5 | 42.9% (14) | 6.2% (16) | 6.2% (16) | 14.3% (14) | 0.0% (14) | 12.5% (16) | 25.0% (16) |
| gemini-3.8-flash | 21.4% (14) | 6.2% (16) | 43.8% (16) | 33.3% (9) | 71.4% (14) | 13.3% (15) | - |
| gemini-3.1-pro-preview | 7.1% (14) | 14.3% (7) | - | - | - | - | - |
| moonshotai.kimi-k2.5 | 21.4% (14) | 6.2% (16) | 6.2% (16) | 35.7% (14) | 7.1% (14) | 6.2% (16) | 18.8% (16) |
| qwen.qwen3-vl-235b-a22b | 14.3% (14) | 0.0% (16) | 12.5% (16) | 0.0% (14) | 0.0% (14) | 6.2% (16) | 0.0% (16) |
| mistral.mistral-large-3-675b-instruct | 7.1% (14) | 6.2% (16) | 12.5% (16) | 21.4% (14) | 0.0% (14) | 18.8% (16) | 18.8% (16) |
| google.gemma-3-27b-it | 7.1% (14) | 0.0% (16) | 6.2% (16) | 7.1% (14) | 14.3% (14) | 6.2% (16) | 0.0% (16) |
| gemma-4-31b-it-4bit | 0.0% (3) | 0.0% (3) | 0.0% (3) | 0.0% (3) | 0.0% (3) | 0.0% (3) | 66.7% (3) |
| Qwen2.5-VL-3B-Instruct-4bit | 14.3% (14) | 0.0% (16) | 6.2% (16) | 0.0% (14) | 35.7% (14) | 6.2% (16) | 0.0% (16) |
| gpt-oss-120b-maas | 14.3% (14) | 0.0% (16) | 0.0% (16) | 14.3% (14) | 7.1% (14) | 12.5% (16) | 0.0% (16) |

## Break-point level per module (first level < 50%, single-seed sweep)

Read off the seed-42 eval set (200 tasks per module over d1-d14, so about 7-14 per level per model). The canonical break-points (fresh seeds, k=10/20 per probed level, 4 models) are in reports/breaksearch.md; the deck and video use those.

| model | alarm_log | annunciator | gauge | lcd | pid_count | shift_diff | trend |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 6 | 13 | - | - | - | - | 13 |
| claude-sonnet-5-5 | 11 | 13 | 12 | - | - | - | 13 |
| claude-haiku-5-5 | 6 | 12 | 8 | 14 | 9 | 13 | 13 |
| gemini-3.8-flash | 14 | 13 | 8 | 13 | - | 14 | - |
| gemini-3.1-pro-preview | 14 | 13 | n/a | n/a | n/a | n/a | n/a |
| moonshotai.kimi-k2.5 | 6 | 8 | 6 | 13 | 8 | 11 | 11 |
| qwen.qwen3-vl-235b-a22b | 6 | 4 | 6 | 11 | 7 | 8 | 11 |
| mistral.mistral-large-3-675b-instruct | 6 | 4 | 3 | 7 | 7 | 7 | 6 |
| google.gemma-3-27b-it | 4 | 1 | 1 | 9 | 1 | 3 | 3 |
| gemma-4-31b-it-4bit | 9 | 6 | 7 | 13 | 7 | 3 | 6 |
| Qwen2.5-VL-3B-Instruct-4bit | 2 | 1 | 1 | 3 | 3 | 4 | 2 |
| gpt-oss-120b-maas | 1 | 1 | 1 | 1 | 2 | 1 | 1 |

## Spend (this run, live calls)

- claude-haiku-5-5: $0.60 (1022 calls)
- claude-opus-5-5: $12.29 (590 calls)
- claude-sonnet-5-5: $7.35 (1022 calls)
- gemini-3.1-pro-preview: $4.13 (82 calls)
- gemini-3.8-flash: $4.76 (376 calls)
- google.gemma-3-27b-it: $0.20 (1026 calls)
- mistral.mistral-large-3-675b-instruct: $0.75 (1026 calls)
- moonshotai.kimi-k2.5: $3.39 (1098 calls)
- openai/gpt-oss-120b-maas: $0.06 (590 calls)
- qwen.qwen3-vl-235b-a22b: $3.34 (1074 calls)

Vertex rows are billed in INR (85 INR/USD). The Vertex cap was 700 INR; calls already in flight when it tripped took the total to about 761 INR (61 INR, 8.7% over).

# Wrong answers, picked deterministically (2 families per model)

| model | family | d | question | truth | model answer | image |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | spotdiff | 5 | The right picture was made from the left one with a few edits. How many differences are there? | 2 | 4 | [claude-haiku-5-5__spotdiff-s42-00038.png](claude-haiku-5-5__spotdiff-s42-00038.png) |
| claude-haiku-5-5 | binding | 2 | How many small blue objects are there? | 0 | 3 | [claude-haiku-5-5__binding-s42-00053.png](claude-haiku-5-5__binding-s42-00053.png) |
| claude-sonnet-5-5 | spotdiff | 3 | Does the right picture contain an object that is missing from the left picture? Answer yes or no. | no | yes | [claude-sonnet-5-5__spotdiff-s42-00062.png](claude-sonnet-5-5__spotdiff-s42-00062.png) |
| claude-sonnet-5-5 | binding | 2 | How many small blue objects are there? | 0 | 3 | [claude-sonnet-5-5__binding-s42-00053.png](claude-sonnet-5-5__binding-s42-00053.png) |
| claude-opus-5-5 | binding | 2 | How many small blue objects are there? | 0 | 3 | [claude-opus-5-5__binding-s42-00053.png](claude-opus-5-5__binding-s42-00053.png) |
| claude-opus-5-5 | spotdiff | 5 | Does the right picture contain an object that is missing from the left picture? Answer yes or no. | no | yes | [claude-opus-5-5__spotdiff-s42-00118.png](claude-opus-5-5__spotdiff-s42-00118.png) |
| Qwen2.5-VL-3B-Instruct-4bit | gauge | 1 | What time does the clock show? Answer as H:MM. | 5:00 | 1:30 | [Qwen2.5-VL-3B-Instruct-4bit__gauge-s42-00003.png](Qwen2.5-VL-3B-Instruct-4bit__gauge-s42-00003.png) |
| Qwen2.5-VL-3B-Instruct-4bit | grid | 1 | Moving one cell at a time up, down, left or right, and never entering a black cell, what is the fewest number of moves from the green cell to the red cell? | 3 | 1 | [Qwen2.5-VL-3B-Instruct-4bit__grid-s42-00007.png](Qwen2.5-VL-3B-Instruct-4bit__grid-s42-00007.png) |
| gemma-4-31b-it-4bit | gauge | 1 | What time does the clock show? Answer as H:MM. | 5:00 | 4:00 | [gemma-4-31b-it-4bit__gauge-s42-00003.png](gemma-4-31b-it-4bit__gauge-s42-00003.png) |
| gemma-4-31b-it-4bit | spotdiff | 3 | Does the right picture contain an object that is missing from the left picture? Answer yes or no. | no | yes | [gemma-4-31b-it-4bit__spotdiff-s42-00102.png](gemma-4-31b-it-4bit__spotdiff-s42-00102.png) |
| random | grid | 1 | Moving one cell at a time up, down, left or right, and never entering a black cell, what is the fewest number of moves from the green cell to the red cell? | 3 | 10 | [random__grid-s42-00007.png](random__grid-s42-00007.png) |
| random | counting | 2 | How many orange shapes are in the image? | 1 | 7 | [random__counting-s42-00008.png](random__counting-s42-00008.png) |

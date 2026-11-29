# SceneTruth

Procedural visual task factory: synthetic images plus questions whose answers are true by construction and re-derived independently from the pixels.

    make install      # local venv (uv)
    make test         # test suite
    make demo         # 5 tasks, keyless random baseline, one wrong answer shown
    make docker-demo  # same, inside a clean python:3.11-slim container

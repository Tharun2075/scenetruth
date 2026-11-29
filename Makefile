PY ?= $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python)
IMAGE ?= scenetruth:latest
.PHONY: install test demo-data demo hashes docker-build docker-demo docker-t4 clean
install:
	uv venv --python 3.11 .venv || true
	uv pip install --python $(PY) -e '.[dev]'
test:
	$(PY) -m pytest -q
demo-data:
	$(PY) -m scenetruth.cli make --seed 42 --n 80 --out out --run demo
# keyless demo: 20 fresh tasks, 5 shown, answered by the seeded random baseline
demo:
	$(PY) -m scenetruth.cli make --seed 42 --n 20 --out out --run demo5
	$(PY) -m scenetruth.cli demo --run out/demo5 --model random
# sorted "task_id png_sha256" list of a run, for cross-machine repeatability (T4)
hashes:
	$(PY) -c "import json,sys;[print(t['task_id'],t['meta']['png_sha256']) for t in sorted((json.loads(l) for l in open('$(RUN)/tasks.jsonl')),key=lambda t:t['task_id'])]"
docker-build:
	docker build -t $(IMAGE) .
docker-demo: docker-build
	docker run --rm $(IMAGE)
docker-t4: docker-build
	mkdir -p out/docker
	docker run --rm -v $(CURDIR)/out/docker:/app/out $(IMAGE) sh -c "PY=/app/.venv/bin/python; \$$PY -m scenetruth.cli make --seed 42 --n 1000 --out out --run seed42 >/dev/null && make -s hashes PY=\$$PY RUN=out/seed42 > out/hashes.txt"
clean:
	rm -rf out/demo out/demo5

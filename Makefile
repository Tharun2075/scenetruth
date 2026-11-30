PY ?= $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python)
IMAGE ?= scenetruth:latest
.PHONY: install test report validate determinism demo-data demo hashes docker-build docker-demo docker-t4 clean
install:
	uv venv --python 3.11 .venv || true
	uv pip install --python .venv/bin/python -e '.[dev]'
test:
	$(PY) -m pytest -q
VRUN ?= out/b21-seed42
# re-render every published number from the stored canonical run (no API key)
report:
	$(PY) scripts/report.py
	$(PY) scripts/report_numbers.py
validate:
	test -f $(VRUN)/run.json || $(PY) -m scenetruth.cli make --seed 42 --n 1400 --families hmi --upto 14 --out $(dir $(VRUN)) --run $(notdir $(VRUN))
	$(PY) -m scenetruth.cli validate --run $(VRUN) --out validation
determinism:
	$(PY) scripts/determinism.py --seed 42 --n 1400 --log validation/determinism.log
demo-data:
	$(PY) -m scenetruth.cli make --seed 42 --n 80 --out out --run demo
# keyless demo: 20 fresh tasks, 5 shown, answered by the seeded random baseline
demo:
	$(PY) -m scenetruth.cli make --seed 42 --n 20 --out out --run demo5
	$(PY) -m scenetruth.cli demo --run out/demo5 --model random --all --pool 20
# keyless local model: SmolVLM-500M on CPU, all 20 demo tasks (weights baked into the Docker image)
demo-cpu:
	$(PY) -m scenetruth.cli demo --run out/demo5 --model cpu --all --pool 20
# sorted "task_id png_sha256" list of a run, for cross-machine repeatability (T4)
hashes:
	$(PY) -c "import json,sys;[print(t['task_id'],t['meta']['png_sha256']) for t in sorted((json.loads(l) for l in open('$(RUN)/tasks.jsonl')),key=lambda t:t['task_id'])]"
docker-build:
	docker build -t $(IMAGE) .
# keyless demo in the image: random baseline, then SmolVLM-500M on CPU, 20 tasks each (no tests)
docker-demo: docker-build
	docker run --rm $(IMAGE) sh -c "make demo && make demo-cpu"
docker-test: docker-build
	docker run --rm $(IMAGE) make test
docker-t4: docker-build
	mkdir -p out/docker
	docker run --rm -v $(CURDIR)/out/docker:/app/out $(IMAGE) sh -c "PY=/app/.venv/bin/python; \$$PY -m scenetruth.cli make --seed 42 --n 1000 --out out --run seed42 >/dev/null && make -s hashes PY=\$$PY RUN=out/seed42 > out/hashes.txt"
clean:
	rm -rf out/demo out/demo5

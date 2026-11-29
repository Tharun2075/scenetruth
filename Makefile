PY ?= .venv/bin/python
.PHONY: install test demo-data clean
install:
	uv venv --python 3.11 .venv || true
	uv pip install --python $(PY) -e '.[dev]'
test:
	$(PY) -m pytest -q
demo-data:
	$(PY) -m scenetruth.cli make --seed 42 --n 80 --out out --run demo
clean:
	rm -rf out/demo

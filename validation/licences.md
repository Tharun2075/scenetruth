# Licence scan

Command: `uvx pip-licenses --python .venv/bin/python --format=markdown --with-urls --order=license` (run 2026-11-29 on the project venv).

Result: 89 installed packages; **no GPL, AGPL, LGPL, non-commercial or unknown licence**. The shipped runtime (numpy, pillow, matplotlib, scipy, ImageHash, PyWavelets, typer and their dependencies) is BSD, MIT, Apache-2.0, ISC, PSF or MPL-2.0 (certifi, tqdm). The venv also holds optional local-model tools (mlx, mlx-vlm) used only for the local baseline; they are MIT and are not dependencies of the package.

Fonts: DejaVu Sans / Sans Mono (Bitstream Vera licence, permissive, redistribution allowed), text in `scenetruth/assets/LICENSE_DEJAVU`.

| Name               | Version    | License                                            | URL                                                                                |
|--------------------|------------|----------------------------------------------------|------------------------------------------------------------------------------------|
| ImageHash          | 4.3.2      | 2-clause BSD License                               | https://github.com/JohannesBuchner/imagehash                                       |
| transformers       | 5.24.1     | Apache 2.0 License                                 | https://github.com/huggingface/transformers                                        |
| anthropic          | 2.14.0     | Apache Software License                            | https://github.com/anthropics/anthropic-sdk-python                                 |
| datasets           | 5.2.0      | Apache Software License                            | https://github.com/huggingface/datasets                                            |
| distro             | 1.9.0      | Apache Software License                            | https://github.com/python-distro/distro                                            |
| google-auth        | 2.63.1     | Apache Software License                            | https://github.com/googleapis/google-cloud-python/tree/main/packages/google-auth   |
| huggingface_hub    | 2.5.0      | Apache Software License                            | https://github.com/huggingface/huggingface_hub                                     |
| opencv-python      | 5.1.0.95   | Apache Software License                            | https://github.com/opencv/opencv-python                                            |
| requests           | 2.34.2     | Apache Software License                            | https://github.com/psf/requests                                                    |
| safetensors        | 0.8.0      | Apache Software License                            | https://github.com/huggingface/safetensors                                         |
| tenacity           | 9.1.4      | Apache Software License                            | https://github.com/jd/tenacity                                                     |
| tokenizers         | 0.23.3     | Apache Software License                            | https://github.com/huggingface/tokenizers                                          |
| sniffio            | 1.3.1      | Apache Software License; MIT License               | https://github.com/python-trio/sniffio                                             |
| google-genai       | 3.6.1      | Apache-2.0                                         | https://github.com/googleapis/python-genai                                         |
| hf-xet             | 1.8.0      | Apache-2.0                                         | https://github.com/huggingface/xet-core                                            |
| opentelemetry-api  | 1.45.2     | Apache-2.0                                         | https://github.com/open-telemetry/opentelemetry-python/tree/main/opentelemetry-api |
| pyarrow            | 26.0.1     | Apache-2.0                                         | https://arrow.apache.org/                                                          |
| python-multipart   | 0.0.34     | Apache-2.0                                         | https://github.com/Kludex/python-multipart                                         |
| sentencepiece      | 0.2.3      | Apache-2.0                                         | https://github.com/google/sentencepiece                                            |
| tzdata             | 2026.6     | Apache-2.0                                         | https://github.com/python/tzdata                                                   |
| regex              | 2026.11.25 | Apache-2.0 AND CNRI-Python                         | https://github.com/mrabarnett/mrab-regex                                           |
| packaging          | 26.4       | Apache-2.0 OR BSD-2-Clause                         | https://github.com/pypa/packaging                                                  |
| cryptography       | 50.0.2     | Apache-2.0 OR BSD-3-Clause                         | https://github.com/pyca/cryptography                                               |
| Jinja2             | 3.1.6      | BSD License                                        | https://github.com/pallets/jinja/                                                  |
| contourpy          | 1.3.3      | BSD License                                        | https://github.com/contourpy/contourpy                                             |
| cycler             | 0.12.1     | BSD License                                        | https://matplotlib.org/cycler/                                                     |
| dill               | 0.4.1      | BSD License                                        | https://github.com/uqfoundation/dill                                               |
| kiwisolver         | 1.5.1      | BSD License                                        | https://github.com/nucleic/kiwi                                                    |
| multiprocess       | 0.70.19    | BSD License                                        | https://github.com/uqfoundation/multiprocess                                       |
| pyasn1_modules     | 0.4.2      | BSD License                                        | https://github.com/pyasn1/pyasn1-modules                                           |
| scipy              | 1.17.1     | BSD License                                        | https://scipy.org/                                                                 |
| Pygments           | 2.21.0     | BSD-2-Clause                                       | https://pygments.org                                                               |
| pyasn1             | 0.6.5      | BSD-2-Clause                                       | https://github.com/pyasn1/pyasn1                                                   |
| xxhash             | 4.1.0      | BSD-2-Clause                                       | https://github.com/ifduyue/python-xxhash                                           |
| MarkupSafe         | 3.0.4      | BSD-3-Clause                                       | https://github.com/pallets/markupsafe/                                             |
| click              | 8.5.1      | BSD-3-Clause                                       | https://github.com/pallets/click/                                                  |
| fsspec             | 2026.9.0   | BSD-3-Clause                                       | https://github.com/fsspec/filesystem_spec                                          |
| httpcore           | 1.0.9      | BSD-3-Clause                                       | https://www.encode.io/httpcore/                                                    |
| httpcore2          | 2.16.2     | BSD-3-Clause                                       | https://github.com/pydantic/httpx2                                                 |
| httpx              | 0.29.0     | BSD-3-Clause                                       | https://github.com/encode/httpx                                                    |
| httpx2             | 2.16.2     | BSD-3-Clause                                       | https://github.com/pydantic/httpx2                                                 |
| idna               | 3.20       | BSD-3-Clause                                       | https://github.com/kjd/idna                                                        |
| pandas             | 3.1.1      | BSD-3-Clause                                       | https://pandas.pydata.org                                                          |
| pycparser          | 3.12       | BSD-3-Clause                                       | https://github.com/eliben/pycparser                                                |
| python-dateutil    | 4.0.0      | BSD-3-Clause                                       | https://github.com/dateutil/dateutil                                               |
| starlette          | 1.10.0     | BSD-3-Clause                                       | https://github.com/Kludex/starlette                                                |
| uvicorn            | 0.55.0     | BSD-3-Clause                                       | https://uvicorn.dev/                                                               |
| websockets         | 17.4       | BSD-3-Clause                                       | https://github.com/python-websockets/websockets                                    |
| numpy              | 2.4.6      | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | https://numpy.org                                                                  |
| shellingham        | 1.5.4      | ISC License (ISCL)                                 | https://github.com/sarugaku/shellingham                                            |
| annotated-doc      | 0.0.7      | MIT                                                | https://github.com/fastapi/annotated-doc                                           |
| annotated-types    | 0.8.0      | MIT                                                | https://github.com/annotated-types/annotated-types                                 |
| anyio              | 4.16.0     | MIT                                                | https://anyio.readthedocs.io/en/stable/versionhistory.html                         |
| charset-normalizer | 3.5.3      | MIT                                                | https://github.com/jawah/charset_normalizer/blob/master/CHANGELOG.md               |
| fastapi            | 0.165.0    | MIT                                                | https://github.com/fastapi/fastapi                                                 |
| filelock           | 4.3.2      | MIT                                                | https://github.com/tox-dev/filelock                                                |
| fonttools          | 4.69.1     | MIT                                                | http://github.com/fonttools/fonttools                                              |
| iniconfig          | 2.3.1      | MIT                                                | https://github.com/pytest-dev/iniconfig                                            |
| jiter              | 0.19.0     | MIT                                                | https://github.com/pydantic/jiter/                                                 |
| llguidance         | 1.9.1      | MIT                                                | https://github.com/microsoft/llguidance                                            |
| miniaudio          | 1.73       | MIT                                                | https://github.com/irmen/pyminiaudio                                               |
| mlx                | 0.32.5     | MIT                                                | https://github.com/ml-explore/mlx                                                  |
| mlx-audio          | 0.6.8      | MIT                                                | https://www.neywalabs.ai                                                           |
| mlx-metal          | 0.32.5     | MIT                                                | https://github.com/ml-explore/mlx                                                  |
| pydantic           | 2.14.4     | MIT                                                | https://github.com/pydantic/pydantic                                               |
| pydantic_core      | 2.50.5     | MIT                                                | https://github.com/pydantic                                                        |
| pyparsing          | 3.3.3      | MIT                                                | https://github.com/pyparsing/pyparsing/                                            |
| pytest             | 9.2.0      | MIT                                                | https://docs.pytest.org/en/latest/                                                 |
| scenetruth         | 0.1.0      | MIT                                                | UNKNOWN                                                                            |
| sounddevice        | 0.5.6      | MIT                                                | https://github.com/spatialaudio/python-sounddevice/                                |
| truststore         | 0.10.5     | MIT                                                | https://github.com/sethmlarson/truststore                                          |
| typer              | 0.29.3     | MIT                                                | https://github.com/fastapi/typer                                                   |
| typing-inspection  | 0.4.5      | MIT                                                | https://github.com/pydantic/typing-inspection                                      |
| urllib3            | 2.8.0      | MIT                                                | https://github.com/urllib3/urllib3/blob/main/CHANGES.rst                           |
| PyWavelets         | 1.9.0      | MIT AND BSD-3-Clause                               | https://github.com/PyWavelets/pywt                                                 |
| PyYAML             | 6.0.4      | MIT License                                        | https://pyyaml.org/                                                                |
| docstring_parser   | 0.18.0     | MIT License                                        | https://github.com/rr-/docstring_parser                                            |
| h11                | 0.16.0     | MIT License                                        | https://github.com/python-hyper/h11                                                |
| markdown-it-py     | 4.3.0      | MIT License                                        | https://github.com/executablebooks/markdown-it-py                                  |
| mdurl              | 0.1.2      | MIT License                                        | https://github.com/executablebooks/mdurl                                           |
| mlx-vlm            | 0.8.1      | MIT License                                        | https://www.neywalabs.ai                                                           |
| pluggy             | 1.7.0      | MIT License                                        | https://github.com/pytest-dev/pluggy                                               |
| rich               | 15.0.0     | MIT License                                        | https://github.com/Textualize/rich                                                 |
| cffi               | 2.1.1      | MIT-0                                              | https://cffi.readthedocs.io/en/latest/whatsnew.html                                |
| pillow             | 13.0.0     | MIT-CMU                                            | https://python-pillow.org                                                          |
| tqdm               | 4.70.1     | MPL-2.0 AND MIT                                    | https://tqdm.github.io                                                             |
| certifi            | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0)               | https://github.com/certifi/python-certifi                                          |
| typing_extensions  | 4.16.0     | PSF-2.0                                            | https://github.com/python/typing_extensions                                        |
| matplotlib         | 3.11.2     | Python Software Foundation License                 | https://matplotlib.org                                                             |

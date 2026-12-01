PYTHON ?= python
.PHONY: install test benchmark data api web up down

install:
	$(PYTHON) -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.7.1+cpu'
	$(PYTHON) -m pip install -c requirements-linux-cpu.lock.txt -e '.[test]'

test:
	$(PYTHON) -m pytest

data:
	$(PYTHON) scripts/fetch_esol.py

benchmark: data
	$(PYTHON) -m atlas.training
	$(PYTHON) -m atlas.graph

api:
	$(PYTHON) -m uvicorn atlas.api:app --reload --port 8000

web:
	cd frontend && npm ci --no-audit && npm run dev

up:
	docker compose up --build --wait

down:
	docker compose down

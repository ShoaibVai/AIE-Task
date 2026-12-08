.PHONY: up down test lint migrate seed eval smoke

PYTHON ?= .venv/bin/python
PYTEST ?= $(PYTHON) -m pytest
RUFF ?= $(PYTHON) -m ruff
MYPY ?= $(PYTHON) -m mypy
ALEMBIC ?= $(PYTHON) -m alembic

up:
	docker compose up -d --build

down:
	docker compose down

test:
	$(PYTEST)

lint:
	$(RUFF) check app tests scripts
	$(MYPY) app

migrate:
	$(ALEMBIC) upgrade head

seed:
	$(PYTHON) scripts/generate_dataset.py --out data/dataset

eval:
	$(PYTHON) scripts/evaluate.py --dataset data/dataset --out docs/EVALUATION.md

smoke:
	$(PYTHON) scripts/smoke.py

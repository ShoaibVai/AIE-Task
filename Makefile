.PHONY: up down test lint migrate seed eval eval-dev smoke

ifeq ($(OS),Windows_NT)
PYTHON ?= .venv/Scripts/python.exe
else
PYTHON ?= .venv/bin/python
endif
PYTEST ?= $(PYTHON) -m pytest
RUFF ?= $(PYTHON) -m ruff
MYPY ?= $(PYTHON) -m mypy
ALEMBIC ?= $(PYTHON) -m alembic.config
SPLIT ?= test
EVAL_OUT ?= $(if $(filter dev,$(SPLIT)),data/eval_dev.md,docs/EVALUATION.md)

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
	$(PYTHON) scripts/evaluate.py --dataset data/dataset --split $(SPLIT) --out $(EVAL_OUT)

eval-dev:
	$(PYTHON) scripts/evaluate.py --dataset data/dataset --split dev --out data/eval_dev.md

smoke:
	$(PYTHON) scripts/smoke.py

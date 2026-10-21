.PHONY: install backend frontend test sandbox-image local-model db

local-model:
	docker desktop enable model-runner
	docker model pull ai/gpt-oss:20B-UD-Q4_K_XL

install:
	python3 -m venv .venv313 && .venv313/bin/python -m pip install -e ".[dev]"
	cd frontend && npm install

sandbox-image:
	docker pull python:3.13-slim

db:
	docker compose up -d postgres

backend:
	.venv313/bin/uvicorn app.api:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	.venv313/bin/python -m pytest
	cd frontend && npm test

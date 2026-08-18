# Makefile for Nifty100 Financial Platform

PYTHON = venv/Scripts/python
PIP = venv/Scripts/pip
PYTEST = venv/Scripts/pytest

.PHONY: load ratios test report dashboard api clean

load:
	$(PYTHON) src/etl/loader.py

ratios:
	@echo "Ratios calculation stub"

test:
	$(PYTEST) tests/ --cov=src --cov-report=term-missing

report:
	@echo "Report generation stub"

dashboard:
	venv/Scripts/streamlit run src/dashboard.py

api:
	venv/Scripts/uvicorn src.api:app --reload

clean:
	@powershell -Command "if (Test-Path db/nifty100.db) { Remove-Item db/nifty100.db -Force }"
	@powershell -Command "if (Test-Path output) { Remove-Item output -Recurse -Force }"
	@powershell -Command "if (Test-Path .pytest_cache) { Remove-Item .pytest_cache -Recurse -Force }"
	@powershell -Command "if (Test-Path .coverage) { Remove-Item .coverage -Force }"

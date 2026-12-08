.PHONY: install lint test eval-offline eval-live adk-web adk-run tf-validate clean

install:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -e ".[dev]"

lint:
	ruff check geo_equity_advisor tests

test:
	pytest tests/ -m "not live_eval" -v

eval-offline:
	pytest tests/test_eval_harness.py -v

eval-live:
	adk eval geo_equity_advisor evals/golden_equity_evalset.evalset.json --config_file_path=evals/test_config.json --print_detailed_results

adk-web:
	adk web --port 8000 .

adk-run:
	adk run geo_equity_advisor

tf-validate:
	cd infra/terraform && terraform fmt -check -recursive && terraform init -backend=false && terraform validate

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ data/*.db

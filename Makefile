.PHONY: verify backend frontend

verify:
	python3 scripts/verify.py all

backend:
	python3 scripts/verify.py backend

frontend:
	python3 scripts/verify.py frontend

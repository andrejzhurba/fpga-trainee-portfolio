PYTHON := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
SIM ?= icarus
.PHONY: test lint synth demo verify clean uart-example sensor-example
test:
	$(PYTHON) scripts/run_tests.py --sim $(SIM)
lint:
	$(PYTHON) scripts/check_rtl.py lint
synth:
	$(PYTHON) scripts/check_rtl.py synth
demo:
	$(PYTHON) scripts/make_demo.py
uart-example:
	$(PYTHON) examples/uart_ascii/run.py
sensor-example:
	$(PYTHON) scripts/fir_case_study.py
verify: test lint synth demo
clean:
	rm -rf build

.DEFAULT_GOAL := build

MPC60_PYTHON ?= python3.12
MPC60_HXCFE ?= hxcfe
MPC60_NASM ?= nasm
MPC60_MAME ?= mame
MPC60_DRIVER ?= mpc60scsi
MPC60_OUTPUT ?= build
MPC60_STEM ?= HELLO
MPC60_RESERVE_BYTES ?= 1536
MPC60_DATA_NAME ?= TOOLDATA.BIN
MPC60_DEBUG ?= 0
MPC60_SCENARIO ?= scenario.json
MPC60_TITLE ?= HELLO MPC60

export MPC60_TOOLS MPC60_ROM MPC60_SUPPORT MPC60_MCP_PYTHON
export MPC60_PYTHON MPC60_HXCFE MPC60_NASM MPC60_MAME MPC60_DRIVER MPC60_OUTPUT MPC60_STEM MPC60_TITLE
export MPC60_RESERVE_BYTES MPC60_DATA_FILE MPC60_DATA_NAME MPC60_DEBUG MPC60_SCENARIO

.PHONY: init measure build test scenario

init:
	@set -eu; \
	source="$${MPC60_TOOLS:?Set MPC60_TOOLS to the installed Tools directory}/examples/hello/page.asm"; \
	test -r "$$source"; \
	set -C; cat "$$source" > page.asm

measure:
	@set -eu; \
	project=$$(pwd -P); \
	cd "$${MPC60_TOOLS:?Set MPC60_TOOLS to the installed Tools directory}"; \
	"$$MPC60_PYTHON" -B -m tools.measure --page "$$project/page.asm" \
	  --reserve-bytes "$$MPC60_RESERVE_BYTES" --nasm "$$MPC60_NASM" --data-name "$$MPC60_DATA_NAME"

build:
	@set -eu; \
	project=$$(pwd -P); \
	cd "$${MPC60_TOOLS:?Set MPC60_TOOLS to the installed Tools directory}"; \
	set -- --rom "$${MPC60_ROM:?Set MPC60_ROM to your stock B5 ROM}" \
	  --nasm "$$MPC60_NASM" --hxcfe "$$MPC60_HXCFE" --page "$$project/page.asm" \
	  --reserve-bytes "$$MPC60_RESERVE_BYTES" --stem "$$MPC60_STEM" --data-name "$$MPC60_DATA_NAME" \
	  --out "$$project/$$MPC60_OUTPUT"; \
	if [ -n "$${MPC60_DATA_FILE:-}" ]; then set -- "$$@" --data-file "$$MPC60_DATA_FILE"; fi; \
	if [ "$$MPC60_DEBUG" = 1 ]; then set -- "$$@" --debug-listing; fi; \
	"$$MPC60_PYTHON" -B -m tools.build "$$@"

test:
	@set -eu; \
	project=$$(pwd -P); \
	cd "$${MPC60_TOOLS:?Set MPC60_TOOLS to the installed Tools directory}"; \
	PYTHONPATH=. "$${MPC60_MCP_PYTHON:-./local/mcp-venv/bin/python}" -B tests/mcp_live.py \
	  --rom "$${MPC60_ROM:?Set MPC60_ROM to your stock B5 ROM}" \
	  --support-roms "$${MPC60_SUPPORT:?Set MPC60_SUPPORT to your auxiliary ROM directory}" \
	  --media "$$project/$$MPC60_OUTPUT/$${MPC60_STEM}.HFE" \
	  --runs "$$project/mcp-runs" --title "$$MPC60_TITLE" --mame "$$MPC60_MAME" --driver "$$MPC60_DRIVER"

scenario:
	@set -eu; \
	project=$$(pwd -P); \
	cd "$${MPC60_TOOLS:?Set MPC60_TOOLS to the installed Tools directory}"; \
	"$${MPC60_MCP_PYTHON:-./local/mcp-venv/bin/python}" -B -m tools.run_scenario \
	  "$$project/$$MPC60_SCENARIO" \
	  --rom "$${MPC60_ROM:?Set MPC60_ROM to your stock B5 ROM}" \
	  --support-roms "$${MPC60_SUPPORT:?Set MPC60_SUPPORT to your auxiliary ROM directory}" \
	  --media "$$project/$$MPC60_OUTPUT/$${MPC60_STEM}.HFE" \
	  --runs "$$project/scenario-runs" --mame "$$MPC60_MAME" --driver "$$MPC60_DRIVER"

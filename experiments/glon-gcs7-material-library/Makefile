GCS6_BIN ?= /mnt/d/repos/glon-worktrees/glon-gcs6-openktg/experiments/glon-gcs6-openktg/build/glon-gcs6
GCS6_ROOT ?= /mnt/d/repos/glon-worktrees/glon-gcs6-openktg
export GCS6_BIN
export GLON_ROOT := $(GCS6_ROOT)

all:
	@true

test:
	python3 tests/test_library.py

regression:
	$(MAKE) -C $(GCS6_ROOT)/experiments/glon-gcs6-openktg test

freeze:
	sha256sum $(GCS6_BIN) $(GCS6_ROOT)/experiments/glon-gcs6-openktg/glon_raylib_host.c \
	  $(GCS6_ROOT)/experiments/glon-gcs6-openktg/oktg_adapter.cpp \
	  $(GCS6_ROOT)/experiments/glon-gcs6-openktg/host-components.glon \
	  $(GCS6_ROOT)/experiments/glon-gcs6-openktg/openktg-ops.json

.PHONY: all test regression freeze

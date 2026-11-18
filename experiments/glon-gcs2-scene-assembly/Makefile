CC ?= cc
CFLAGS ?= -O2 -std=c17 -Wall -Wextra
ROOT := ../..
RAYLIB_SRC ?= /tmp/glon-raylib-build/raylib-5.5/src
RAYLIB_LIB ?= /tmp/glon-raylib-build/build/raylib/libraylib.a
BUILD := build
TARGET := $(BUILD)/glon-gcs2
SRC := glon_raylib_host.c $(ROOT)/r0_s1_session.c $(ROOT)/r0_s1_runtime.c $(ROOT)/r0_s1_g1a_live.c $(ROOT)/r0_s1_g1a.c $(ROOT)/r0_s1_show.c $(ROOT)/s1.c
CFLAGS += -I$(ROOT) -I$(RAYLIB_SRC) $(shell pkg-config --cflags x11 2>/dev/null)
LIBS := $(RAYLIB_LIB) -lGL -lm -lpthread -ldl -lrt -lX11

all: $(TARGET)

$(TARGET): $(SRC) $(ROOT)/r0_s1.h $(ROOT)/m1_layout.h $(ROOT)/s1.h | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $(SRC) $(LIBS)

$(BUILD):
	mkdir -p $@

run: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET)

test: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --test
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --scene-test scene-control-room.gcs
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --scene-test scene-third.gcs
	./tests/test_scene_config.sh

shots: $(TARGET)
	mkdir -p evidence
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --shots evidence

bench: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --bench 600

bench7: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --bench7 600

clean:
	rm -rf $(BUILD)

.PHONY: all run test shots bench bench7 clean

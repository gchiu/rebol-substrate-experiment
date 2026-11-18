CC ?= cc
CFLAGS ?= -O2 -std=c17 -Wall -Wextra
ROOT := ../..
RAYLIB_SRC ?= /tmp/glon-raylib-build/raylib-5.5/src
RAYLIB_LIB ?= /tmp/glon-raylib-build/build/raylib/libraylib.a
BUILD := build
TARGET := $(BUILD)/glon-gcs5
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
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --scene-test scene-texture-graph.gcs
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --material-test scene-graph-cache.gcs
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --multi-test scene-multiroom-graph.gcs
	./tests/test_graph_config.sh
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --material-test scene-material-test.gcs
	./tests/test_materials.sh
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --multi-test scene-multiroom.gcs
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --multi-test scene-multiroom-3.gcs
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --scene-test scene-control-room.gcs
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --scene-test scene-third.gcs
	./tests/test_scene_config.sh
	./tests/test_multiroom_config.sh

shots: shots-medical

shots-medical: $(TARGET)
	mkdir -p evidence/medical
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene.gcs ./$(TARGET) --shots evidence/medical

shots-control: $(TARGET)
	mkdir -p evidence/control
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene-control-room.gcs ./$(TARGET) --shots evidence/control

shots-third: $(TARGET)
	mkdir -p evidence/third
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene-third.gcs ./$(TARGET) --shots evidence/third

shots-multi: $(TARGET)
	mkdir -p evidence/multiroom
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene-multiroom.gcs ./$(TARGET) --shots evidence/multiroom

shots-multi3: $(TARGET)
	mkdir -p evidence/multiroom-3
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene-multiroom-3.gcs ./$(TARGET) --shots evidence/multiroom-3

shots-acceptance3: $(TARGET)
	mkdir -p evidence/acceptance3
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene-multiroom-3-accept.gcs ./$(TARGET) --shots evidence/acceptance3

bench: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --bench 600

bench7: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --bench7 600

clean:
	rm -rf $(BUILD)

.PHONY: all run test shots shots-medical shots-control shots-third shots-multi shots-multi3 shots-acceptance3 bench bench7 clean

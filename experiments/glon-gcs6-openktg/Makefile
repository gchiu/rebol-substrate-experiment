CC ?= cc
CXX ?= c++
CFLAGS ?= -O2 -std=c17 -Wall -Wextra
CXXFLAGS ?= -O2 -std=c++11 -Wall -Wextra -fwrapv
LDFLAGS ?=
ROOT := ../..
RAYLIB_SRC ?= /tmp/glon-raylib-build/raylib-5.5/src
RAYLIB_LIB ?= /tmp/glon-raylib-build/build/raylib/libraylib.a
BUILD := build
TARGET := $(BUILD)/glon-gcs6
RAYLIB_CFLAGS := -I$(RAYLIB_SRC) $(shell pkg-config --cflags x11 2>/dev/null)
CORE_CFLAGS := -I$(ROOT) -I.
CORE_SRC := $(ROOT)/r0_s1_session.c $(ROOT)/r0_s1_runtime.c $(ROOT)/r0_s1_g1a_live.c $(ROOT)/r0_s1_g1a.c $(ROOT)/r0_s1_show.c $(ROOT)/s1.c
CORE_OBJ := $(BUILD)/r0_s1_session.o $(BUILD)/r0_s1_runtime.o $(BUILD)/r0_s1_g1a_live.o $(BUILD)/r0_s1_g1a.o $(BUILD)/r0_s1_show.o $(BUILD)/s1.o
HOST_OBJ := $(BUILD)/glon_raylib_host.o
OKTG_OBJ := $(BUILD)/oktg_adapter.o $(BUILD)/openktg-gentexture.o
LIBS := $(RAYLIB_LIB) -lGL -lm -lpthread -ldl -lrt -lX11

all: $(TARGET)

$(TARGET): $(HOST_OBJ) $(CORE_OBJ) $(OKTG_OBJ) | $(BUILD)
	$(CXX) $(LDFLAGS) -o $@ $(HOST_OBJ) $(CORE_OBJ) $(OKTG_OBJ) $(LIBS)

$(BUILD):
	mkdir -p $@

$(HOST_OBJ): glon_raylib_host.c oktg_adapter.h $(ROOT)/r0_s1.h $(ROOT)/m1_layout.h $(ROOT)/s1.h | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) $(RAYLIB_CFLAGS) -c $< -o $@

$(BUILD)/r0_s1_session.o: $(ROOT)/r0_s1_session.c | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) -c $< -o $@
$(BUILD)/r0_s1_runtime.o: $(ROOT)/r0_s1_runtime.c | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) -c $< -o $@
$(BUILD)/r0_s1_g1a_live.o: $(ROOT)/r0_s1_g1a_live.c | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) -c $< -o $@
$(BUILD)/r0_s1_g1a.o: $(ROOT)/r0_s1_g1a.c | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) -c $< -o $@
$(BUILD)/r0_s1_show.o: $(ROOT)/r0_s1_show.c | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) -c $< -o $@
$(BUILD)/s1.o: $(ROOT)/s1.c | $(BUILD)
	$(CC) $(CFLAGS) $(CORE_CFLAGS) -c $< -o $@

$(BUILD)/oktg_adapter.o: oktg_adapter.cpp oktg_adapter.h third_party/openktg/gentexture.hpp third_party/openktg/types.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -I. -Ithird_party/openktg -c $< -o $@

$(BUILD)/openktg-gentexture.o: third_party/openktg/gentexture.cpp third_party/openktg/gentexture.hpp third_party/openktg/types.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -w -Ithird_party/openktg -c $< -o $@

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
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --oktg-test scene-openktg-test.gcs
	./tests/test_openktg_config.sh
	./tests/test_gcs5_compat.sh
	./$(ROOT)/check-frozen-s1.sh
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

shots-openktg: $(TARGET)
	mkdir -p evidence/openktg
	GLON_ROOT=$(abspath $(ROOT)) GCS_CONFIG=scene-openktg.gcs ./$(TARGET) --shots evidence/openktg

bench: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --bench 600

bench7: $(TARGET)
	GLON_ROOT=$(abspath $(ROOT)) ./$(TARGET) --bench7 600

clean:
	rm -rf $(BUILD)

.PHONY: all run test shots shots-medical shots-control shots-third shots-multi shots-multi3 shots-openktg bench bench7 clean

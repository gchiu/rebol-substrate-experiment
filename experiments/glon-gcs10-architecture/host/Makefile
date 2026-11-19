CC ?= cc
CXX ?= c++
CFLAGS ?= -O2 -std=c17 -Wall -Wextra
CXXFLAGS ?= -O2 -std=c++11 -Wall -Wextra -fwrapv
ROOT := ../../..
RAYLIB_SRC ?= /tmp/glon-raylib-build/raylib-5.5/src
RAYLIB_LIB ?= $(RAYLIB_SRC)/libraylib.a
BUILD := build
TARGET := $(BUILD)/glon-gcs10
CORE_SRC := $(ROOT)/r0_s1_session.c $(ROOT)/r0_s1_runtime.c $(ROOT)/r0_s1_g1a_live.c $(ROOT)/r0_s1_g1a.c $(ROOT)/r0_s1_show.c $(ROOT)/s1.c
CORE_OBJ := $(BUILD)/r0_s1_session.o $(BUILD)/r0_s1_runtime.o $(BUILD)/r0_s1_g1a_live.o $(BUILD)/r0_s1_g1a.o $(BUILD)/r0_s1_show.o $(BUILD)/s1.o
HOST_OBJ := $(BUILD)/glon_raylib_host.o
OKTG_OBJ := $(BUILD)/oktg_adapter.o $(BUILD)/gentexture.o
LIBS := $(RAYLIB_LIB) -lGL -lm -lpthread -ldl -lrt -lX11

all: $(TARGET)

$(TARGET): $(HOST_OBJ) $(CORE_OBJ) $(OKTG_OBJ) | $(BUILD)
	$(CXX) -o $@ $(HOST_OBJ) $(CORE_OBJ) $(OKTG_OBJ) $(LIBS)

$(BUILD):
	mkdir -p $@

$(HOST_OBJ): glon_raylib_host.c oktg_adapter.h $(ROOT)/r0_s1.h $(ROOT)/m1_layout.h $(ROOT)/s1.h | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -I. -I$(RAYLIB_SRC) -c $< -o $@

$(BUILD)/r0_s1_session.o: $(ROOT)/r0_s1_session.c | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -c $< -o $@
$(BUILD)/r0_s1_runtime.o: $(ROOT)/r0_s1_runtime.c | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -c $< -o $@
$(BUILD)/r0_s1_g1a_live.o: $(ROOT)/r0_s1_g1a_live.c | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -c $< -o $@
$(BUILD)/r0_s1_g1a.o: $(ROOT)/r0_s1_g1a.c | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -c $< -o $@
$(BUILD)/r0_s1_show.o: $(ROOT)/r0_s1_show.c | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -c $< -o $@
$(BUILD)/s1.o: $(ROOT)/s1.c | $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -c $< -o $@
$(BUILD)/oktg_adapter.o: oktg_adapter.cpp oktg_adapter.h third_party/openktg/gentexture.hpp third_party/openktg/types.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -I. -Ithird_party/openktg -c $< -o $@
$(BUILD)/gentexture.o: third_party/openktg/gentexture.cpp third_party/openktg/gentexture.hpp third_party/openktg/types.hpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -w -Ithird_party/openktg -c $< -o $@

clean:
	rm -rf $(BUILD)

.PHONY: all clean

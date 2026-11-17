ROOT := ../..
CC ?= cc
PKG_CONFIG ?= pkg-config
CFLAGS ?= -std=c17 -O2 -Wall -Wextra -I$(ROOT)
# G6h authorized AVP loader expansion: use the otherwise-unused M1 task arena
# as loader space. M1 multi-tasking is not used by this game; frozen S1 is
# untouched. 65000 is the task-table base; the loader remains exclusive of it.
GAME_CPPFLAGS := -DR0S1_HEAP_LIMIT=65000L -DGLON_AVP_G6H=1
SDL_CFLAGS := $(shell $(PKG_CONFIG) --cflags sdl2 2>/dev/null || echo -I/usr/include/SDL2)
SDL_LIBS := $(shell $(PKG_CONFIG) --libs sdl2 2>/dev/null || echo -lSDL2)
BUILD := build
TARGET := $(BUILD)/doom
WIN_BUILD := build-win
WIN_TARGET := $(WIN_BUILD)/doom.exe
WIN_ROOT := ../..
WIN_SDL := ../../.deps/SDL2-2.30.9/x86_64-w64-mingw32
WIN_CC ?= /home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig cc -target x86_64-windows-gnu
WIN_CFLAGS := -std=c17 -O2 -Wall -Wextra -I$(WIN_ROOT) -DSDL_MAIN_HANDLED -I$(WIN_SDL)/include
WIN_LIBS := -L$(WIN_SDL)/lib $(WIN_SDL)/lib/libSDL2.dll.a -lopengl32 -lwinmm -lole32 -loleaut32 -luuid -limm32 -lversion -lpsapi
SRCS := doom-host.c $(ROOT)/r0_s1_session.c $(ROOT)/r0_s1_runtime.c $(ROOT)/s1.c
OPCODE_TARGET := $(BUILD)/doom-opcode
all: $(TARGET)

$(WIN_TARGET): doom-host.c textures.h weapon_sprites.h alien_sprites_g5s.h $(WIN_ROOT)/r0_s1.h $(WIN_ROOT)/m1_layout.h $(WIN_ROOT)/s1.h | $(WIN_BUILD)
	$(WIN_CC) $(WIN_CFLAGS) $(GAME_CPPFLAGS) -o $@ doom-host.c $(WIN_ROOT)/r0_s1_session.c $(WIN_ROOT)/r0_s1_runtime.c $(WIN_ROOT)/s1.c $(WIN_LIBS)

windows: $(WIN_TARGET)
$(BUILD):
	@mkdir -p $@

$(WIN_BUILD):
	@mkdir -p $@
$(TARGET): doom-host.c textures.h weapon_sprites.h alien_sprites_g5s.h $(ROOT)/r0_s1.h $(ROOT)/m1_layout.h $(ROOT)/s1.h | $(BUILD)
	$(CC) $(CFLAGS) $(GAME_CPPFLAGS) $(SDL_CFLAGS) -o $@ $(SRCS) $(SDL_LIBS) -lGL -lm -lpthread

# Diagnostic build: instrumented COPY of frozen S1 (s1_prof.c), for event counts only.
# The production binary above still links the frozen s1.c. This target is not
# part of the game default and changes no production semantics.
$(OPCODE_TARGET): doom-host.c textures.h weapon_sprites.h alien_sprites_g5s.h $(ROOT)/r0_s1.h $(ROOT)/m1_layout.h $(ROOT)/s1.h $(ROOT)/s1_prof.h $(ROOT)/s1_prof.c | $(BUILD)
	$(CC) $(CFLAGS) $(GAME_CPPFLAGS) -DDOOM_S1_PROFILE $(SDL_CFLAGS) -o $@ doom-host.c $(ROOT)/r0_s1_session.c $(ROOT)/r0_s1_runtime.c $(ROOT)/s1_prof.c $(SDL_LIBS) -lm -lpthread

broadphase-test: $(TARGET)
	python3 tests/compare_g6n2_broadphase.py

bench-tools:
	$(MAKE) -C bench

diagnostics: $(OPCODE_TARGET) bench-tools

test: $(TARGET)
	python3 tests/check-textures.py
	python3 tests/check_aliens.py
	python3 tests/check_g5s_alien.py
	python3 tests/check_g5j_textures.py
	python3 tests/check_g5x_door.py
	python3 tests/check_g5x2_door.py
	python3 tests/check_g6a_audio.py
	python3 tests/check_space_assets.py
	python3 tests/check_g6m_layout.py
	python3 tests/check_g6b_audio.py
	./$(TARGET) --self-test
	./$(TARGET) --projection-test
	./$(TARGET) --input-test
	./$(TARGET) --look-test
	./$(TARGET) --pitch-input-test
	./$(TARGET) --camera-test
	./$(TARGET) --g6i2-gameplay-test
	./$(TARGET) --tracker-test
	./$(TARGET) --resize-test
	./$(TARGET) --stationary-test
	./$(TARGET) --entrance-test
	./$(TARGET) --collision-probe-test
	./$(TARGET) --g6l-station-test
	./$(TARGET) --g6l-traversal-test
	./$(TARGET) --g6m-station-test
	./$(TARGET) --g6m-traversal-test
	./$(TARGET) --g6n-door-test
	./$(TARGET) --g6n-orientation-test
	./$(TARGET) --g6n-audio-test
	./$(TARGET) --gl-g6n-shots /tmp/glon-g6n-shots 960 600 --no-audio
	./$(TARGET) --multi-alien-test
	./$(TARGET) --cocoon-test
	./$(TARGET) --gl-cocoon-shots /tmp/glon-g6j-cocoon 960 600 --no-audio
	./$(TARGET) --gl-cocoon-occlusion /tmp/glon-g6j2-occlusion 960 600 --no-audio
	./$(TARGET) --gl-cocoon-states /tmp/glon-g6j2-states 960 600 --no-audio
	./$(TARGET) --title-test /tmp/glon-g6i-title 960 600 --no-audio
	./$(TARGET) --tracker-multi-test
	./$(TARGET) --gl-scuttler-probe /tmp/glon-g6h1-probe 960 600
	./$(TARGET) --gl-g6h2-test /tmp/glon-g6h2-test 960 600
	./$(TARGET) --jump-test
	./$(TARGET) --alien-collision-test
	./$(TARGET) --combat-test
	./$(TARGET) --door-sync-test
	./$(TARGET) --corpse-stability-test
	./$(TARGET) --muzzle-anchor-test
	./$(TARGET) --flat-surfaces --objects-test
	./$(TARGET) --self-test --raw-wall
	./$(TARGET) --trace
	./$(TARGET) --audio-test
	./$(TARGET) --sfx-test
	./$(TARGET) --audio-e2e
	cd $(ROOT) && ./check-frozen-s1.sh

run: $(TARGET)
	DOOM_ROOT=$(ROOT) ./$(TARGET)

bench: $(TARGET)
	DOOM_ROOT=$(ROOT) ./$(TARGET) --bench 60

clean:
	rm -rf $(BUILD)
.PHONY: all windows test broadphase-test run bench bench-tools diagnostics clean

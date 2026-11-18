CC ?= cc
CFLAGS ?= -O2 -std=c17 -Wall -Wextra
ROOT := ../..
BUILD := build
TARGET := $(BUILD)/world-test
SRC := tests/world_test.c $(ROOT)/r0_s1_runtime.c $(ROOT)/r0_s1_session.c $(ROOT)/s1.c

all: $(TARGET)

$(TARGET): $(SRC) world.glon $(ROOT)/r0_s1.h $(ROOT)/s1.h $(ROOT)/m1_layout.h
	mkdir -p $(BUILD)
	$(CC) $(CFLAGS) -I$(ROOT) -o $@ $(SRC)

test: $(TARGET)
	./$(TARGET) $(ROOT)

clean:
	rm -rf $(BUILD)

.PHONY: all test clean

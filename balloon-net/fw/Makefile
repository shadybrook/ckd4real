# balloon-net flight firmware
#   make test   host build of the core + simulated board, unit tests and two simulated flights
#   make arm    compile-check every core file for the STM32WLE5 (Cortex-M4, no FPU) and print sizes
# Run from balloon-net/:  make -C fw test

CC ?= cc
ARMCC ?= arm-none-eabi-gcc
ARMSIZE ?= arm-none-eabi-size
SRC := $(wildcard src/*.c)
SIM := hal/sim/board_sim.c
WARN := -std=c11 -Wall -Wextra -Werror -Wshadow -Wno-missing-field-initializers
HOST := $(WARN) -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer
ARM := $(WARN) -DFW_FREESTANDING -ffreestanding -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Os \
       -ffunction-sections -fdata-sections
BUILD := build

.PHONY: test arm clean
test: $(BUILD)/test_unit $(BUILD)/test_flight
	./$(BUILD)/test_unit
	cd .. && ./fw/$(BUILD)/test_flight

$(BUILD)/test_unit: tests/test_unit.c $(SRC) $(SIM) src/*.h hal/sim/sim.h | $(BUILD)
	$(CC) $(HOST) -o $@ tests/test_unit.c $(SRC) $(SIM) -lm

$(BUILD)/test_flight: tests/test_flight.c $(SRC) $(SIM) src/*.h hal/sim/sim.h | $(BUILD)
	$(CC) $(HOST) -O2 -o $@ tests/test_flight.c $(SRC) $(SIM) -lm

arm: | $(BUILD)/arm
	@for f in $(SRC); do $(ARMCC) $(ARM) -c $$f -o $(BUILD)/arm/$$(basename $$f .c).o || exit 1; done
	@$(ARMSIZE) -t $(BUILD)/arm/*.o

$(BUILD) $(BUILD)/arm:
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# balloon-net flight firmware
#   make test   host build of the core + simulated board, unit tests and two simulated flights
#   make arm    compile-check every core file for the STM32WLE5 (Cortex-M4, no FPU) and print sizes
#   make stm32  build the flashable L1 image (build/stm32/l1.elf, .bin, .hex) with ST's HAL + SubGHz_Phy
# Run from balloon-net/:  make -C fw test

CC ?= cc
BUILD := build
ARMCC ?= arm-none-eabi-gcc
ARMSIZE ?= arm-none-eabi-size
SRC := $(wildcard src/*.c)
SIM := hal/sim/board_sim.c
WARN := -std=c11 -Wall -Wextra -Werror -Wshadow -Wno-missing-field-initializers
# AddressSanitizer when it works on this host (Apple clang 16's ASan aborts at start-up on macOS 27); UBSan always
ASAN_OK := $(shell mkdir -p $(BUILD) && printf 'int main(void){return 0;}' | \
             $(CC) -x c -fsanitize=address -o $(BUILD)/.asan_probe - 2>/dev/null && sh -c './$(BUILD)/.asan_probe; exit $$?' >/dev/null 2>&1 && echo yes)
SAN := $(if $(ASAN_OK),address$(comma)undefined,undefined)
comma := ,
HOST := $(WARN) -O1 -g -fsanitize=$(SAN) -fno-sanitize-recover=undefined -fno-omit-frame-pointer
ARM := $(WARN) -DFW_FREESTANDING -ffreestanding -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Os \
       -ffunction-sections -fdata-sections

.PHONY: test arm stm32 clean
test: $(BUILD)/test_unit $(BUILD)/test_flight $(BUILD)/test_libc_min
	./$(BUILD)/test_unit
	./$(BUILD)/test_libc_min
	cd .. && ./fw/$(BUILD)/test_flight

$(BUILD)/test_unit: tests/test_unit.c $(SRC) $(SIM) src/*.h hal/sim/sim.h | $(BUILD)
	$(CC) $(HOST) -o $@ tests/test_unit.c $(SRC) $(SIM) -lm

$(BUILD)/test_libc_min: tests/test_libc_min.c hal/stm32wl/libc_min/libc_min.c | $(BUILD)
	$(CC) $(WARN) -O1 -o $@ tests/test_libc_min.c -lm

$(BUILD)/test_flight: tests/test_flight.c $(SRC) $(SIM) src/*.h hal/sim/sim.h | $(BUILD)
	$(CC) $(HOST) -O2 -o $@ tests/test_flight.c $(SRC) $(SIM) -lm

arm: | $(BUILD)/arm
	@for f in $(SRC); do $(ARMCC) $(ARM) -c $$f -o $(BUILD)/arm/$$(basename $$f .c).o || exit 1; done
	@$(ARMSIZE) -t $(BUILD)/arm/*.o

# ------------------------------------------------------------------ the board image
TP := third_party
CUBE := hal/stm32wl/cube
OBJCOPY ?= arm-none-eabi-objcopy
PROFILE ?= PROFILE_TIER_H
MCU := -mcpu=cortex-m4 -mthumb -mfloat-abi=soft
DEFS := -DUSE_HAL_DRIVER -DSTM32WLE5xx -DFW_PROFILE=$(PROFILE)
INCS := -isystem hal/stm32wl/libc_min/include -I$(CUBE)/Inc -I$(TP)/STM32WLxx_HAL_Driver/Inc \
        -I$(TP)/CMSIS/Device/Include -I$(TP)/CMSIS/Core/Include -I$(TP)/SubGHz_Phy/radio_driver \
        -I$(TP)/Utilities/timer -I$(TP)/Utilities/misc -Isrc
BASE := $(MCU) $(DEFS) $(INCS) -ffreestanding -Os -g -ffunction-sections -fdata-sections -std=c11
OWN_CFLAGS := $(BASE) -Wall -Wextra -Werror -Wno-missing-field-initializers
ST_CFLAGS := $(BASE) -w
OWN_SRC := $(SRC) hal/stm32wl/board_stm32wl.c hal/stm32wl/main_stm32wl.c $(wildcard $(CUBE)/Src/*.c) \
           hal/stm32wl/libc_min/libc_min.c
ST_SRC := $(filter-out %_template.c,$(wildcard $(TP)/STM32WLxx_HAL_Driver/Src/stm32wlxx_hal*.c)) \
          $(TP)/SubGHz_Phy/radio_driver/radio.c $(TP)/SubGHz_Phy/radio_driver/radio_driver.c \
          $(TP)/SubGHz_Phy/radio_driver/radio_fw.c $(TP)/Utilities/timer/stm32_timer.c \
          $(TP)/Utilities/misc/stm32_mem.c $(TP)/CMSIS/Device/Source/system_stm32wlxx.c
OBJ32 := $(BUILD)/stm32
OWN_OBJ := $(patsubst %.c,$(OBJ32)/%.o,$(OWN_SRC))
ST_OBJ := $(patsubst %.c,$(OBJ32)/%.o,$(ST_SRC)) $(OBJ32)/startup_stm32wle5xx.o

stm32: $(OBJ32)/l1.bin $(OBJ32)/l1.hex
	@arm-none-eabi-size $(OBJ32)/l1.elf

$(OWN_OBJ): $(OBJ32)/%.o: %.c src/*.h $(CUBE)/Inc/*.h
	@mkdir -p $(dir $@)
	@echo "  CC   $<"
	@$(ARMCC) $(OWN_CFLAGS) -c $< -o $@

$(patsubst %.c,$(OBJ32)/%.o,$(ST_SRC)): $(OBJ32)/%.o: %.c $(CUBE)/Inc/*.h
	@mkdir -p $(dir $@)
	@$(ARMCC) $(ST_CFLAGS) -c $< -o $@

$(OBJ32)/startup_stm32wle5xx.o: $(TP)/CMSIS/Device/Source/startup_stm32wle5xx.s
	@mkdir -p $(dir $@)
	@$(ARMCC) $(MCU) -c $< -o $@

$(OBJ32)/l1.elf: $(OWN_OBJ) $(ST_OBJ) hal/stm32wl/l1_flash.ld
	@echo "  LD   $@"
	@$(ARMCC) $(MCU) -nostdlib -T hal/stm32wl/l1_flash.ld -Wl,--gc-sections -Wl,-Map=$(OBJ32)/l1.map \
	    -Wl,--print-memory-usage -o $@ $(OWN_OBJ) $(ST_OBJ) -lgcc

$(OBJ32)/l1.bin: $(OBJ32)/l1.elf
	$(OBJCOPY) -O binary $< $@

$(OBJ32)/l1.hex: $(OBJ32)/l1.elf
	$(OBJCOPY) -O ihex $< $@

$(BUILD) $(BUILD)/arm:
	mkdir -p $@

clean:
	rm -rf $(BUILD)

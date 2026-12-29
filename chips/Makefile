# FabZero Wave-1 Virtual Chip Pack Makefile
# Targets:
#   make test   - Build & run C99 host unit tests (GCC/Clang)
#   make wasm   - Compile all 7 Wave-1 chips to .wasm (requires Emscripten `emcc`)
#   make clean  - Remove build outputs

CC      ?= gcc
CFLAGS  := -std=c99 -O2 -UNDEBUG -Wall -Wextra -Werror
EMCC    := emcc
CHIPS   := pca9685 pca9555 ina226 bme280 vl53l0x pcf8563 drv8833
TESTBIN := tests/test_chips

.PHONY: test wasm clean

test:
	$(CC) $(CFLAGS) tests/test_chips.c -lm -o $(TESTBIN)
	./$(TESTBIN)

wasm:
	@for c in $(CHIPS); do \
		echo "Building $$c/$$c.chip.wasm ..."; \
		$(EMCC) -std=c99 -O2 -s STANDALONE_WASM=1 --no-entry \
			-I common $$c/$$c.chip.c -o $$c/$$c.chip.wasm || exit 1; \
	done
	@echo "Built all $(words $(CHIPS)) WASM chips."

clean:
	rm -f $(TESTBIN) */*.chip.wasm

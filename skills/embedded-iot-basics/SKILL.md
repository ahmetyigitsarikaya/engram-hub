---
name: embedded-iot-basics
description: >-
  Develop reliable memory-constrained embedded and IoT firmware in C/C++/Rust
  (no_std) with zero dynamic heap allocation in hot paths, ISR safety,
  deterministic UART/SPI/I2C/MQTT protocols, watchdog timers, and signed OTA
  updates.
triggers:
  - embedded
  - iot
  - firmware
  - rtos
  - mqtt
  - uart
  - spi
  - i2c
  - no_std
  - ota
tools:
  - tools/security_code_auditor.py
  - memory:search_memory
priority: medium
---

# Embedded & IoT Firmware Engineering

On microcontrollers with kilobytes of RAM and zero swap, heap fragmentation, missed interrupts, or unverified OTA updates brick hardware in the field.

## 1. Memory, Stack & Interrupt (ISR) Discipline
- **Zero Dynamic Heap in Control Loops**: Pre-allocate fixed-size static buffers, ring buffers, and `heapless` collections at compile/init time. Never call `malloc`/`free` inside periodic tasks or ISRs.
- **Minimal ISR Execution**: Keep Interrupt Service Routines microseconds short—read hardware register, push to a lock-free ring buffer / set atomic flag / signal RTOS queue (`FromISR`), and defer all parsing/logging to a task thread.
- **Volatile & Atomics**: Use `volatile` strictly for memory-mapped hardware registers (MMIO), never as a substitute for thread-safe atomics/critical sections when sharing multi-byte state between ISR and main loop.
- **Watchdog Timers**: Enable hardware watchdog timers and feed them ONLY when all critical tasks confirm forward progress—never blindly inside a timer ISR.

## 2. Protocols (UART / SPI / I2C / MQTT) & Secure OTA
- **Framed, Bounded Wire Protocols**: Frame serial/packet payloads with length bounds + CRC-16/32 checksums; enforce strict receive timeouts so partial frames cannot stall the state machine.
- **MQTT & Network Security**: Use TLS (with pinned CA cert) + per-device credentials (never shared hardcoded fleet passwords), exponential backoff with jitter on reconnect, and clean LWT (Last Will & Testament) status topics.
- **A/B Signed OTA Updates**: Download firmware into an inactive flash slot, verify cryptographic signature (Ed25519/ECDSA) and SHA-256 before flipping boot slot, and auto-rollback to the previous slot if self-test fails after reboot.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** call `printf()`, `malloc()`, blocking I2C/UART delays, or non-ISR mutexes inside an interrupt handler.
- **NEVER** ship unsigned OTA firmware over plain HTTP or embed one global hardcoded Wi-Fi/MQTT secret across all devices.
- **NEVER** ignore bus error/NACK recovery (e.g., stuck I2C SDA line recovery).

## 4. Verification Commands
```bash
# Host unit tests for protocol parsers/state machines + cross-compile size check
# arm-none-eabi-size firmware.elf / cargo check --target thumbv7em-none-eabihf
```

## 5. Pre-Delivery Checklist
- [ ] Zero heap allocation inside runtime loop or ISRs; stack high-water marks verified.
- [ ] Packet parsers tested on truncated, corrupted-CRC, and max-length inputs.
- [ ] Watchdog recovery and signed A/B OTA rollback path verified.

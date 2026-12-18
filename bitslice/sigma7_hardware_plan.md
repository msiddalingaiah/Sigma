# Sigma 7 Hybrid Hardware Plan

Working plan for building the reimagined Sigma 7 as real hardware: discrete
3.3 V logic for the datapath, with lights on the registers, and a single
iCE40 FPGA (iceFUN) for control. This records decisions made so far and the
questions still open. It complements
[`sigma7_cpu_design.md`](../reimagined/sigma7_cpu_design.md) (the CPU as
designed by SDS) and [`Sigma7CPU.v`](../reimagined/verilog/Sigma7CPU.v) (the
phase-accurate RTL), both in `reimagined/`.

## Goals

- Real registers you can watch: LEDs on A, B, C, D, P and Q, with phase and
  instruction single stepping.
- Faithful to the Sigma 7 architecture and phase structure, with a few
  documented compromises.
- Only parts that are still in production. No vintage '181s or '182s.
- Fully open toolchain: Yosys, nextpnr and IceStorm for the FPGA; Osprey for
  the boards.

## Scope

The integer Sigma: loads and stores at every width, integer arithmetic
including multiply and divide, logical operations, shifts, branches, stack
instructions, and RD/WD console I/O. **Floating point and decimal are
deferred.** They would mostly add control steps and the E register, not new
datapath hardware.

## System overview

| Unit | Implementation |
|---|---|
| Control | 1 card: socketed iceFUN (iCE40HX8K), multiplexed inputs and a pipeline register |
| Datapath | 4 identical 8-bit slice boards: ALU, shifter, A, B, C, D, RR, LEDs |
| Address and memory | 2 cards: address (P, Q, R, address mux, MAR, LEDs) and memory (SRAM, MDR, RR M copy, read aligner, C shadow) |
| Interconnect | passive backplane, seven PCIe x16 card-edge slots, about 90 signals per slice |

All logic is 74HC at 3.3 V, matching the iCE40's 3.3 V I/O. Nothing is 5 V.

## Control unit (one iceFUN)

The FPGA runs from its PLL (about 32-48 MHz) and generates the machine clock
(about 3 MHz), so it gets 8-10 internal cycles per machine phase. It uses
them to multiplex its I/O.

**Inputs: multiplex what's stable, keep direct what arrives late.**
- An 8-bit input bus with 3 select lines reads up to 8 groups through '244s.
  The instruction word is read once at ENDE (four groups), and the sequencer
  keeps its own copy of every field it needs: I, opcode, R, X, shift type,
  LCFI bits and so on.
- P[25:31] (the shift count) is read through the same mux, and the shift
  counter lives inside the FPGA. P itself only ever counts up.
- Signals that settle late in the phase get direct pins: ALU zero, sign,
  carry, overflow, and EA < 16.

**Outputs: a pipeline (microinstruction) register.**
- During each phase, the FPGA writes the *next* phase's control lines into
  first-rank latches, 8 bits at a time, over an 8-bit output bus with 3
  select lines and a strobe.
- At the machine clock edge, all of them transfer at once into second-rank
  '574s, so every control line changes together, exactly at the edge.

**Pin budget**

| Signal | Pins |
|---|---|
| Multiplexed input bus + selects | 11 |
| Direct late inputs | ~6 |
| Control output bus + selects + strobe | 12 |
| Machine clock out | 1 |
| Write strobe (timed pulse late in the phase, for RR writes) | 1 |
| Scan chain: load, clock, data in | 3 |
| Front panel link: data, clock, latch (later) | 3 |
| **Total** | **~37 of 45** |

That leaves about 8 pins for interrupts, traps and console switches.

**Inside the FPGA:** phase sequencing, O, CC, branch decisions, the shift
counter, and run/halt/step control. The onboard 4×8 LED matrix shows phase,
O and CC. The four buttons are run, halt, step-phase and step-instruction
(or reset). The **console** also lives here: the existing [`Console.v`](../reimagined/verilog/Console.v)
(device 0x1001 data, 0x1002 status) runs inside the FPGA and talks to the PC
through the iceFUN's own USB serial port. A debug trace can share that
port later if wanted.

**Interface hardware:** about 4-6 '244s for the input groups and 12 latches
for the two ranks of the pipeline register, about 17 chips. They go on the
address board or a small control-interface board.

Single-cycle (unmultiplexed) control remains possible later with more pins,
if the machine clock ever outgrows the multiplexing.

## Slice board (8 bits, ×4)

| Function | Chips |
|---|---|
| G/P lookup, Dieter Müller's '153 technique | 8 × '153 |
| Sum = P xor carry | 2 × '86 |
| Fast ripple carry within the slice | 2-3 |
| Carry-skip between slices (group P, skip mux) | 1-2 |
| Table-line buffer (the 8 lines go to all 32 '153s) | 1 × '244 |
| Shifter on S, after the ALU (tri-state, so Q can drive S) | 8 × '251 |
| A input mux (RR R copy, S, C) | 4 × '153 |
| A, D | 2 × '377 (octal flip-flop with clock enable) |
| B (A:B shift partner), separate inputs and outputs so its LEDs are always true | 2 × '194 |
| B onto the S bus (storing the low half of a product) | 1 × '541 |
| C (transparent latch, as in the original) | 1 × '573 |
| RR R copy (this slice's byte of all 16 registers) | 1 × AS6C62256 (32K×8, 55 ns) |
| LEDs for A, B, C, D, grouped in hex fours (optional: footprints always there, populate if wanted) | 32 LEDs + 4 resistor arrays |
| Scan chain: snapshot of A, B, C, D, shifted out serially to the FPGA | 4 × '165 |

About 38 ICs, on a **4 × 4.5 in card on 4 layers** (signal / ground /
power / signal) with a PCIe x16 card edge (see "Backplane"). See "Lights,
scan chain and front panel" below.

**ALU.** Inputs are A and D; the output is the S bus. Dieter's design uses
each '153 as two programmable gates (A and D on the select lines, a 4-bit
truth table on the data inputs), producing generate and propagate. The
propagate table is XOR, so sum = P xor carry. Disabling the carry gives the
logic functions. This one structure covers add, subtract, AND, OR, XOR,
invert, pass A and pass D. Reference: http://6502.org/users/dieter/a2/a2_1.htm

**Carry.** Dieter's alternating-polarity ripple within each slice, about one
gate delay per bit. Carry-skip between slices uses a '30 group propagate and
a mux. Worst case is about 16 gate delays plus 2 mux delays.

**Shifter.** The Sigma shifts the adder output, so the shifter follows the
ALU. The 8 '251 inputs are: pass, L1, R1, L4, R4, R2, byte align and
halfword align. All 8 are now used. R2 scales the index register for byte
addressing. The aligns replicate bytes 2 and 3 of the pre-shift value,
carried to every slice on a 16-line align bus.

**Registers.** A and D are '377s, because the '574 has no load enable. A and
D don't need tri-state outputs, since they only feed the ALU. B is a pair of '194s
(4-bit universal shift registers: hold, shift left, shift right, load). The
'299 was considered, but its shared I/O pins would sit on the S bus, so its
LEDs would show S, not B. C is a '573, a real transparent latch.

**RR.** Each slice holds the R copy of its byte of all 16 user registers.
The M copy is on the address board. See "User registers and the 0-15
crossover" below.

**What the slice does not hold.** Everything on the memory side of C lives
on the address board: the MDR, the RR M copy, and a shadow of C. The address
board produces the aligned read data that C loads from, so it never needs
to read C or memory data back from the slices.

## Address and memory board

| Function | Chips |
|---|---|
| P[15:31], word address (up-counter only) | 5 × '161/'163 |
| P load mux (S or Q) | 5 × '157 |
| P[32:33], byte offset | 1 × '74 |
| Q | 3 × '377 |
| Q onto the S bus (BAL return address) | 3 × '541 |
| R (loadable counter, for LM/STM stepping later) | 1 × '161 |
| Memory address mux (P, Q, C[15:31], S) | ~10 × '153 |
| MAR: memory address register, clocked at the phase edge | 3 × '574 |
| EA < 16 detect on the address mux output, plus a flag flip-flop beside MAR | 3 ('4078 × 2, gate) |
| RR address muxes, one per copy | 4 × '153 |
| RR M copy (all 4 bytes of the 16 registers) | 4 × AS6C62256 |
| MDR: memory write data, registered from S | 4 × '574 |
| C shadow (bits 15:31), loaded with C from the aligned read data | 3 × '573 |
| Main memory, 512 KB, byte lanes via UB/LB | 2 × IS61LV12816L-10TLI (128K×16, 10 ns) |
| RD data latch (FPGA → memory data byte 3, tri-state) | 1 × '574 |
| LEDs for P and Q (optional) | 36 LEDs + resistor arrays |
| Scan chain: snapshot of P and Q | 5 × '165 |

Counting the table plus the byte and halfword logic below (about 13 chips),
this comes to **about 60 chips plus main memory**, too much for one 4 × 4.5
in card. The natural split is two cards:
- *Address card* (about 35): P, Q, R, the address mux, MAR, EA < 16 detect
  and the RR address muxes.
- *Memory card* (about 25 plus SRAM): main SRAM, MDR, RR M copy, read
  aligner and lane decode, C shadow and the RD latch.

The control unit's input muxes and pipeline register go on the control
card (see "Backplane").

**Byte and halfword access.** In the RTL, [`Memory.v`](../reimagined/verilog/Memory.v) hides this logic. In
hardware it is about 13 chips on this board:

- *P[32:33] (byte offset).* Loaded from the bits shifted out of the low
  slice when the index is scaled. Byte: R2, P[32:33] ← S[30:31]. Halfword:
  R1, P[32] ← S[31], P[33] ← 0. Word and doubleword: 00. About 1 chip.
- *Read aligner* (downward align, between the memory data bus and C):
  - bits 24:31 ← one of memory bytes 0-3 (4 × '153)
  - bits 16:23 ← memory byte 0 or 2, or zero for bytes (2 × '157, using the
    enable for zero)
  - bits 0:15 ← memory bytes 0-1 for words, otherwise a fill line (4 ×
    '157). Fill = bit 16 for halfwords (sign extension, LH), 0 for bytes (LB
    zero-extends).
  - about 10-11 chips plus lane-select decode
- *Write lanes.* Each 128K×16 SRAM's UB and LB pins select its two byte
  lanes, decoded from size and P[32:33] (a '139 plus a few gates). The data comes
  pre-replicated by the shifter's byte or halfword align, so whichever lane
  is enabled gets the right byte.
- *Registers as memory.* Register operands at EA 0-15 pass through the same
  aligner (see "User registers and the 0-15 crossover").

**MAR and MDR.** The RTL's memory is synchronous: an address presented in
phase N returns data in phase N+1, and a write presented in phase N takes
effect at the end of it. With asynchronous SRAM, the same behavior comes
from a memory address register (MAR) and memory data register (MDR), both
clocked at the phase edge. During phase N+1, the SRAM performs one
operation, a read or a write, on the address and data captured at the end
of phase N. This also solves the original's indirect-fetch trick, where the
transparent C drove the address while being overwritten: the address is
already in MAR.

**RD/WD.** The console is in the FPGA, using its multiplexed I/O:
- *WD:* the store data goes to the MDR as for a memory write, but with
  io_select set the SRAM write is suppressed. In the next phase the FPGA
  reads MDR byte 3 through a spare input group.
- *RD:* in the phase where memory would return data, the FPGA puts the
  character or status byte on a spare output-bus latch, whose tri-state
  outputs drive memory data byte 3 in place of the SRAM. It then flows
  through the read aligner into C like any load.
- *Device address:* the FPGA reads the low bits of P through the input
  mux, the same group as the shift count.

This costs one '574 and no extra FPGA pins. The input mux now uses 7 of its
8 groups (4 for the instruction word, 2 for P bits, 1 for MDR byte 3). The
device decode may be partial (low P bits only), which is fine with only a
console on the bus. More inputs later would need a fourth select line.

## Buses

The shared internal bus was a way to save FPGA pins on ALU slices. With the
ALU discrete, the slices can use dedicated paths instead, as the original
did:

- **C bus,** driven only by C, local to each slice: feeds D directly, the A
  input mux and B. The FPGA reads instruction fields from the aligned read
  data at ENDE instead, and the address mux uses the C shadow.
- **S bus,** the shifter output: feeds the A input mux, B and the R copy on
  each slice, and P, the MDR and the M copy on the address board. To let Q
  drive S for BAL (RR[R] ← Q), the shifter uses '251s (tri-state 8:1)
  instead of '151s, so the per-slot S lines are bidirectional.
- **Memory data bus,** on the address board only: SRAM, RR M copy, RD latch
  and MDR on one side, the read aligner on the other. The aligner's output
  goes to each slice's C (8 lines per slot).

No phase can drive one bus from two places, so the conflict check (old open
question 3) is no longer needed.

**A input mux.** A loads from the RR R copy, from S, or from C (LW): 4 ×
'153 per slice, with one spare input.

## User registers and the 0-15 crossover

Word addresses 0-15 name the user registers, not memory, for every memory
reference: operands, indirect pointers, stores, and instruction fetch if the
manual allows execution from registers.

**Two SRAM copies** of the registers: the R copy on the slices (one byte
each) and the M copy on the address board (all four bytes):

| Copy | Read address | Read data goes to | Used for |
|---|---|---|---|
| R copy | R or X | A input mux, same phase | A ← RR[R]; index register reads |
| M copy | MAR[28:31] | memory data bus, in place of main SRAM | operands, indirect pointers and fetches at EA 0-15 |

EX1 of AW, SW, CW, AND, OR and EOR needs both reads in one phase when the EA
is a register.

**Writes go to both copies together** at one address: R (results, BAL) or
P[28:31] (stores to EA 0-15). The data is always the S bus. The write happens
within the phase, using a timed strobe from the FPGA late in the phase,
gated by the pipeline register's write enable. Slice k's RR write enable is
also gated by byte lane k, so STB and STH to a register address write only
the right byte.

**Address muxes** (address board):
- R copy: R, X or P[28:31], bussed to the slices
- M copy: MAR[28:31], R or P[28:31], local to the address board

That's 4 × '153. The backplane carries the R copy's 4 address lines, its
output enable and the write strobe.

**Crossover detection.** EA < 16 is detected on the address mux output
(address bits 15:27 all zero), and the result is registered beside MAR.
- For a store, P is the address source in phase N, so the combinational
  result steers that write to RR and suppresses the main SRAM write that
  MAR/MDR would otherwise do in phase N+1.
- For a read, the registered flag in phase N+1 selects the RR M copy instead
  of main SRAM onto the memory data bus. The value then passes through the
  read aligner like memory, so byte and halfword loads from register
  addresses also work. (The current RTL skips alignment for register
  accesses; check the manual.)

**Register blocks.** The Sigma 7 supports multiple register blocks selected
by the register pointer (LRP). With SRAM, extra blocks are just more address
bits on both copies, at no chip cost.

## Lights, scan chain and front panel

**LEDs on the cards are optional.** Every card has footprints for its
registers' LEDs and resistor arrays (A, B, C and D on each slice; P and Q on
the address card). Populate them or not; nothing else depends on them.

**A scan chain lets the FPGA read every register.** Beside each register
byte sits a '165 (8-bit parallel-in, serial-out shift register):
1. At the end of a phase, the FPGA pulses *scan load*, and every '165 takes
   a snapshot of its register at once.
2. The FPGA then clocks the chain out, one bit at a time, through all the
   cards in series, during the following phase(s).

The chain runs slot to slot through the backplane (scan in and scan out per
slot, plus shared load and clock lines: 4 backplane lines per slot). It's
about 21 '165s in all: 16 on the slices, 5 on the address card. It doesn't
disturb the datapath, so it works while the machine runs as well as when
single stepping. Clocking 164 bits out at 12 MHz takes about 14 µs (about
40 machine phases), so while running, snapshots come every 14 µs or so:
far faster than eyes or a serial link need. When single stepping, every
step gets one.

**What the FPGA does with it:**
- *Front panel (later):* a separate board with all the lights (and
  eventually switches), fed over a 3-wire serial link from the FPGA. The
  panel can be a chain of '595s or a few LED matrix drivers. It works whether
  or not the card LEDs are populated.
- *Debugging:* the FPGA can send the full machine state over the USB serial
  port after each step, so the PC sees A, B, C, D, P and Q alongside the
  console. This shares the port with the console, so it needs a simple
  framing scheme.

## Backplane

Seven slots, each a **PCIe x16 card-edge socket** used only for its
mechanics: 164 contacts (82 per side) at 1.0 mm pitch, with our own pinout.
The cards are standard 1.6 mm FR4, about 4 × 4.5 in, with gold fingers and
a beveled edge. Real PCIe cards must never be plugged in.

| Slot | Card |
|---|---|
| 1-4 | Slices, bytes 0-3 |
| 5 | Address: P, Q, R, address mux, MAR |
| 6 | Memory: SRAM, MDR, RR M copy, read aligner, C shadow |
| 7 | Control: socketed iceFUN, input muxes, pipeline register |

**Signals per slice slot (about 95 of 164):**

| Group | Signals | Count |
|---|---|---|
| Bussed controls | ALU table (8), carry inhibit, carry-in, shifter select (3), A load and mux select (3), D load, C latch enable, B mode (2), B → S enable, shifter → S enable, R-copy address (4) and output enable, RR write strobe, clock, reset, scan load and clock | ~35 |
| Per slot | aligned read data into C (8), S byte (8, bidirectional), byte-lane write enable, slice zero flag | 18 |
| Align bus | bytes 2 and 3 of the pre-shift value, shared by all slices | 16 |
| Neighbor lines | carry in/out, group propagate for the skip, 4 shift lines each way, B serial in/out, scan chain in/out | ~16 |
| Power and ground | | ~10 |

The spare contacts go to extra grounds between signal groups. The slices
are identical; the backplane gives each slot its own per-slot lines and
neighbor connections, which is what keeps the cards interchangeable.

**Clock:** one buffered clock line per slot (a '244 driving separate
series-terminated traces), so every card sees the edge at the same time.

**Power:** 5 V in, with one 3.3 V regulator on the backplane. The machine
draws well under 1 A.

The backplane is passive: two layers might do, but four layers with a ground
plane is safer with about 90 lines per slot.

## Card floor plans

Rough placements for every card, drawn as SVG images in `images/`. In each,
the front edge with the optional LEDs is at the top and the card edge at the
bottom; block sizes are not to scale. The same plans are on the whiteboard
*Sigma 7 hybrid: card floor plans*
(https://claude.ai/artifact/5qLxQy6CBFUDAUNtRUAVe6), where the blocks can be
dragged around.

### Slice card

Data enters from the edge into C, flows through D and A into the ALU, and
leaves through the shifter onto S. Every row runs MSB left to LSB right, so
each '153 sits above the '251 for the same bit. Neighbor lines (carry,
carry-skip, shifts, B serial) leave at the row ends.

![Slice card floor plan](images/floorplan-slice.svg)

### Address card

![Address card floor plan](images/floorplan-address.svg)

### Memory card

![Memory card floor plan](images/floorplan-memory.svg)

### Control card

![Control card floor plan](images/floorplan-control.svg)

### Backplane

![Backplane floor plan](images/floorplan-backplane.svg)

## Timing

A machine phase is about 330 ns (3 MHz):

1. At the clock edge, the pipeline register applies the new control lines.
2. The datapath settles. The ALU carry chain is the long path: about 270 ns
   of carry, plus the output XOR, the shifter and register setup.
3. The next edge loads the results.

74LVC for the carry chain only (about 4 ns per gate) would bring the carry
path near 100 ns if more speed is ever wanted.

## Decisions and compromises

| Decision | Why |
|---|---|
| Integer only; floating point and decimal deferred | Scope |
| 74HC at 3.3 V throughout | Direct connection to the iCE40, no level shifters |
| Dieter's '153 ALU, not the 74181 | '181s and '182s are obsolete and hard to buy |
| 8-bit slices, ALU and registers on one 4-layer board | Small identical boards; LEDs on every register |
| Multiply 1 bit per cycle (32 cycles), not bit-pair (16) | Avoids a D<<1 path and a 2-bit B shift |
| Divide non-restoring, 1 bit per cycle | As on the original |
| Shift count in the FPGA, not in P | P stays a plain up-counter |
| One iceFUN with multiplexed I/O and a pipeline register | Pin margin, one clock domain, no custom FPGA board |
| Console in the FPGA (`Console.v`) via the iceFUN's USB serial | One latch, no UART chip; reuses existing RTL |
| No custom FPGA board | Less work; the iceFUN is enough |
| No GALs; 74HC only outside the FPGA | One kind of logic, no extra programming step |
| MAR and MDR in front of the SRAM | Matches the RTL's synchronous memory timing |
| B as two '194s, not a '299 | Separate outputs, so B's lights always show B |
| Memory side of C (MDR, RR M copy, C shadow) on the address board | About 90 backplane signals per slice instead of 110 |
| PCIe x16 card edge, our own pinout | 164 contacts, cheap sockets, standard 1.6 mm cards |
| ENIG finish with a beveled card edge, no hard gold fingers | Cards are inserted a few dozen times at most; ENIG keeps the edge pads flat and free of tarnish |

## Open questions

1. **Boot address (resolved).** In normal operation, P+4 only goes into P
   (at ENDE), which a counter does directly. The one place the RTL puts P+4
   on the address bus is the boot phase PCP4. Fix: reset P to the first
   instruction's address itself and present plain P in PCP4. No incrementer
   is needed.
2. **Index scaling.** A ← RR[x] shifted for byte, halfword or doubleword
   addressing has to pass through the ALU and shifter, probably costing an
   extra prep phase. Check that it fits the 4-phase prep budget. The
   shifted-out bits go to P[32:33].
3. **The internal bus check (resolved).** Dedicated C, S and memory data
   buses replace the shared internal bus.
4. **RTL restructuring.** Route stack (B±1) and other address arithmetic
   through the adder, as the real machine did. This removes bus sources and
   control lines.
5. **Parts to confirm:** HC propagation delays at 3.3 V for the
   timing budget.
6. **Interconnect:** PCIe x16 card edge chosen; the slice pinout is still
   to be assigned.
7. **Lights (resolved).** Optional LEDs on every card, plus a scan chain so
   the FPGA can read all registers and drive a front panel later.
8. **Osprey:** multilayer support (stackup, inner planes, vias, DRC and
   Gerbers for 4 layers), and card-edge fingers (pads to the board edge on
   both sides, the PCIe outline and key notch) before the cards are laid
   out.

## Development path

1. Restructure the RTL toward the hardware (questions 1-4) and keep the
   Python simulator and Verilog testbench in agreement.
2. Split the RTL into the control unit (iceFUN) and a datapath model
   matching the discrete hardware.
3. Build one slice board first and test it alone, with an iceFUN driving A,
   D and the controls and checking S against the simulator's ALU test
   vectors.
4. Address/memory board, then the full machine running the monitor.

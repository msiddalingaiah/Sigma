# Sigma

Software and hardware recreations of the SDS/Xerox Sigma series of 32-bit
computers (Sigma 5 through 9, and the Xerox 560): simulators, Verilog
implementations of the Sigma 7 CPU, a planned hardware build, and work on
original Sigma software such as the CP-V operating system and the AP
assembler.

## Contents

| Directory | What's there |
|---|---|
| [`java/`](java) | Sigma simulator in Java, with a graphical processor control panel. Runs many of the diagnostics; does not yet fully boot CP-V. |
| [`reimagined/`](reimagined) | Phase-accurate Verilog RTL of the Sigma 7 CPU, modeled on the original hardwired design, with a Python simulator, assembler and monitor. Start with its [README](reimagined/README.md) and [CPU design reference](reimagined/sigma7_cpu_design.md). |
| [`bitslice/`](bitslice) | Plan for building the reimagined Sigma 7 as real hardware: 8-bit slice cards in 74HC logic with lights, address and memory cards, and an iCE40 FPGA for control. See the [hardware plan](bitslice/sigma7_hardware_plan.md). |
| [`Verilog/`](Verilog) | Earlier Verilog CPUs: [`microcoded`](Verilog/microcoded) and [`microcoded-ng`](Verilog/microcoded-ng) (microcoded Sigma 7 implementations), [`statemachine`](Verilog/statemachine), and [`random`](Verilog/random) experiments (multiply, divide). |
| [`pyCP-V/`](pyCP-V) | Xerox UTS / CP-V monitor source, its documentation, and a runnable Python translation of the parts documented so far. See [`C00stap`](pyCP-V/C00stap/README.md). |
| [`AP/`](AP) | The Xerox/Telefile AP assembler: a guide to its source structure and a Python translation ([`ap_project`](AP/ap_project)). |
| [`560/`](560) | Xerox 560 CPU architecture reference, reconstructed from fragmentary documentation, with a block diagram. |
| [`docs/`](docs) | Additional documentation, such as the AP assembler architecture. |
| [`SigmaFiles/`](SigmaFiles) | Sigma program files, mostly diagnostics such as `7decimal`, `7intrap` and `protect`. |

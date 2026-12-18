# Sigma 7 bit-slice hardware

A physical build of the Sigma 7 from the RTL in [`reimagined/`](../reimagined):
four identical 8-bit slice cards (ALU, shifter and registers in 74HC logic,
with lights), address and memory cards, and a control card carrying an
iceFUN (iCE40) FPGA, all on a passive card-edge backplane.

- [Hardware plan](sigma7_hardware_plan.md): decisions, card contents, buses,
  backplane, floor plans and open questions
- [`images/`](images): card floor plans as SVG; `images/floorplan_svg.py`
  redraws them (`python3 floorplan_svg.py .` from inside `images/`)

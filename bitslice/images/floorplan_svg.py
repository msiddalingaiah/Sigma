"""Draw rough floor plans of the Sigma 7 hybrid cards as SVG files."""
import sys
from xml.sax.saxutils import escape

W = 1200            # image width
CARD_X, CARD_W = 40, 1120
PAD, GAP = 28, 18   # inside the card; between boxes
FONT = "Helvetica, Arial, 'DejaVu Sans', sans-serif"

CAT = {  # fill, stroke, title, subtitle
    "reg": ("#E6F1FB", "#185FA5", "#0C447C", "#185FA5"),
    "alu": ("#EEEDFE", "#534AB7", "#3C3489", "#534AB7"),
    "fpga": ("#EAF3DE", "#3B6D11", "#27500A", "#3B6D11"),
    "sup": ("#F1F1EF", "#7A7A76", "#2C2C2A", "#5F5E5A"),
    "led": ("#F1F1EF", "#7A7A76", "#2C2C2A", "#5F5E5A"),
}
LEGEND = [("reg", "Registers and storage"), ("alu", "ALU, shifter, read aligner"),
          ("fpga", "FPGA"), ("sup", "Lights, buffers, muxes, scan chain")]


def text(x, y, s, size, color, weight=400, anchor="middle"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}" '
            f'dominant-baseline="central">{escape(s)}</text>')


def box(x, y, w, h, b):
    fill, stroke, tc, sc = CAT[b["cat"]]
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" '
           f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>']
    if b["cat"] == "led":
        n = b["leds"]
        out.append(text(x + w / 2, y + 22, b["title"], 17, tc, 600))
        step = min(22, (w - 30) / n)
        x0 = x + w / 2 - step * (n - 1) / 2
        for i in range(n):
            cx = x0 + i * step
            out.append(f'<circle cx="{cx:.1f}" cy="{y + h - 22:.1f}" r="6" fill="#E24B4A" '
                       f'stroke="#A32D2D" stroke-width="1"/>')
        return out
    lines = [b["title"]] + ([b["sub"]] if b.get("sub") else []) + ([b["note"]] if b.get("note") else [])
    total = 22 * len(lines)
    ty = y + h / 2 - total / 2 + 11
    for i, s in enumerate(lines):
        if i == 0:
            out.append(text(x + w / 2, ty, s, 18, tc, 600))
        else:
            out.append(text(x + w / 2, ty + 22 * i, s, 15, sc))
    return out


def row_height(row):
    if row.get("h"):
        return row["h"]
    n = max(1 + bool(b.get("sub")) + bool(b.get("note")) for b in row["boxes"])
    return 40 + 22 * n


def card_svg(title, subtitle, rows, edge=True):
    parts = []
    y = 110
    body = []
    for row in rows:
        group = row.get("group")
        if group:
            y += 30
        h = row_height(row)
        boxes = row["boxes"]
        inner = CARD_W - 2 * PAD - (2 * 18 if group else 0)
        avail = inner - GAP * (len(boxes) - 1)
        tw = sum(b.get("w", 1) for b in boxes)
        x = CARD_X + PAD + (18 if group else 0)
        if group:
            body.append(f'<rect x="{CARD_X + PAD:.1f}" y="{y - 30:.1f}" width="{CARD_W - 2 * PAD:.1f}" '
                        f'height="{h + 48:.1f}" rx="10" fill="none" stroke="#534AB7" '
                        f'stroke-width="1.2" stroke-dasharray="6 5"/>')
            body.append(text(CARD_X + PAD + 16, y - 14, group, 15, "#3C3489", 600, "start"))
        for b in boxes:
            w = avail * b.get("w", 1) / tw
            body += box(x, y, w, h, b)
            x += w + GAP
        y += h + (GAP + 18 if group else GAP)
    card_h = y - 110 + PAD - GAP
    parts.append(f'<rect x="{CARD_X}" y="90" width="{CARD_W}" height="{card_h + 20:.1f}" rx="14" '
                 f'fill="#FAFAF7" stroke="#444441" stroke-width="2"/>')
    parts.append(text(CARD_X + CARD_W - 16, 104, "front edge", 13, "#888780", 400, "end"))
    parts += body
    bottom = 90 + card_h + 20
    if edge:
        tab_w = 760
        tx = CARD_X + (CARD_W - tab_w) / 2
        parts.append(f'<rect x="{tx:.1f}" y="{bottom - 2:.1f}" width="{tab_w}" height="46" '
                     f'fill="#FAFAF7" stroke="#444441" stroke-width="2"/>')
        n = 82
        step = (tab_w - 40) / n
        for i in range(n):
            if i == 11:   # key notch position
                continue
            parts.append(f'<rect x="{tx + 20 + i * step:.1f}" y="{bottom + 8:.1f}" '
                         f'width="{step * 0.6:.1f}" height="32" fill="#D4A72C"/>')
        parts.append(f'<rect x="{tx + 20 + 11 * step - 1:.1f}" y="{bottom + 14:.1f}" '
                     f'width="{step + 2:.1f}" height="32" fill="#FFFFFF"/>')
        parts.append(text(W / 2, bottom + 70, "PCIe x16 card edge, to the backplane", 15, "#5F5E5A"))
        bottom += 90
    else:
        bottom += 20
    ly = bottom + 18
    lx = CARD_X
    for cat, label in LEGEND:
        fill, stroke, _, _ = CAT[cat]
        parts.append(f'<rect x="{lx}" y="{ly - 9}" width="18" height="18" rx="4" fill="{fill}" '
                     f'stroke="{stroke}" stroke-width="1.5"/>')
        parts.append(text(lx + 26, ly, label, 14, "#444441", 400, "start"))
        lx += 26 + int(len(label) * 7.1) + 40
    H = ly + 30
    head = [text(CARD_X, 36, title, 26, "#2C2C2A", 600, "start"),
            text(CARD_X, 66, subtitle, 16, "#5F5E5A", 400, "start")]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:.0f}" '
            f'viewBox="0 0 {W} {H:.0f}">'
            f'<rect width="{W}" height="{H:.0f}" fill="#FFFFFF"/>'
            + "".join(head + parts) + "</svg>")


def B(title, sub=None, cat="sup", w=1, note=None):
    return {"title": title, "sub": sub, "cat": cat, "w": w, "note": note}


def L(title, n):
    return {"title": title, "cat": "led", "leds": n, "w": 1}


SLICE = [
    {"boxes": [L("A", 8), L("B", 8), L("C", 8), L("D", 8)], "h": 70},
    {"boxes": [B("C latch", "'573", "reg"), B("D", "'377", "reg"), B("A", "'377", "reg"),
               B("B", "2 × '194", "reg"), B("B to S", "'541")]},
    {"boxes": [B("Scan chain", "4 × '165, one under each of A, B, C, D")]},
    {"boxes": [B("A input mux", "4 × '153: RR, S or C", w=1.8), B("RR R copy", "AS6C62256", "reg", w=1.6),
               B("Table buffer", "'244", w=1.3)]},
    {"group": "ALU (Dieter Müller's '153 design)",
     "boxes": [B("G/P lookup", "8 × '153, one per bit", "alu", w=2), B("Sum", "2 × '86", "alu", w=1),
               B("Carry and skip", "about 5 chips", "alu", w=1.3)]},
    {"boxes": [B("Shifter on S", "8 × '251, tri-state", "alu",
                 note="pass, L1, R1, L4, R4, R2, byte align, halfword align")]},
]

ADDRESS = [
    {"boxes": [L("P", 19), L("Q", 17)], "h": 70},
    {"boxes": [B("P[15:31]", "5 × '161", "reg"), B("P load mux", "5 × '157"),
               B("Byte offset", "'74 + '153", "reg"), B("Q", "3 × '377", "reg")]},
    {"boxes": [B("Scan chain", "5 × '165, under P and Q")]},
    {"boxes": [B("Memory address mux", "~10 × '153: P, Q, C shadow or S", w=2.1), B("MAR", "3 × '574", "reg"),
               B("EA < 16 detect", "2 × '4078 + gate", w=1.2)]},
    {"boxes": [B("Q onto S", "3 × '541"), B("R", "'161", "reg"), B("RR address muxes", "4 × '153", w=1.2)]},
]

MEMORY = [
    {"boxes": [B("Main memory, 512 KB", "2 × IS61LV12816L", "reg"), B("RR M copy", "4 × AS6C62256", "reg")]},
    {"boxes": [B("MDR", "4 × '574", "reg"), B("Lane decode", "'139 + gates"), B("RD latch", "'574")]},
    {"boxes": [B("Read aligner", "4 × '153 + 6 × '157", "alu", w=1.9,
                 note="byte and halfword down, zero or sign fill"), B("C shadow", "3 × '573", "reg")]},
]

CONTROL = [
    {"boxes": [B("iceFUN, in sockets", "iCE40HX8K", "fpga", w=1.6,
                 note="sequencer, decoder, console, shift count"),
               B("Input muxes", "4-6 × '244"), B("Clock buffer", "'244")]},
    {"boxes": [B("Pipeline register, rank 1", "6 × '574"), B("Pipeline register, rank 2", "6 × '574")]},
    {"boxes": [B("Scan chain in, front panel link out", "USB serial on the iceFUN")]},
]


def backplane_svg():
    H = 470
    p = [f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
         text(CARD_X, 36, "Backplane", 26, "#2C2C2A", 600, "start"),
         text(CARD_X, 66, "Passive, 4 layers: seven PCIe x16 card-edge sockets", 16, "#5F5E5A", 400, "start"),
         f'<rect x="{CARD_X}" y="90" width="{CARD_W}" height="300" rx="14" fill="#FAFAF7" '
         f'stroke="#444441" stroke-width="2"/>']
    names = [("Slot 1", "Slice", "byte 0"), ("Slot 2", "Slice", "byte 1"), ("Slot 3", "Slice", "byte 2"),
             ("Slot 4", "Slice", "byte 3"), ("Slot 5", "Address", ""), ("Slot 6", "Memory", ""),
             ("Slot 7", "Control", "")]
    sw, gap = 120, (CARD_W - 2 * PAD - 7 * 120) / 6
    for i, (a, b, c) in enumerate(names):
        x = CARD_X + PAD + i * (sw + gap)
        p.append(f'<rect x="{x + sw / 2 - 17:.1f}" y="116" width="34" height="174" rx="4" fill="#2C2C2A"/>')
        p.append(f'<rect x="{x + sw / 2 - 3:.1f}" y="126" width="6" height="154" rx="2" fill="#6E6E6A"/>')
        cat = "fpga" if b == "Control" else ("reg" if b in ("Address", "Memory") else "alu")
        fill, stroke, tc, sc = CAT[cat]
        p.append(f'<rect x="{x:.1f}" y="300" width="{sw}" height="60" rx="6" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="1.5"/>')
        p.append(text(x + sw / 2, 318, a, 15, tc, 600))
        p.append(text(x + sw / 2, 340, (b + " " + c).strip(), 14, sc))
    p.append(text(W / 2, 420, "3.3 V regulator (5 V in), one buffered clock line per slot, "
                  "scan chain running slot to slot", 15, "#444441"))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            + "".join(p) + "</svg>")


if __name__ == "__main__":
    out = sys.argv[1]
    files = {
        "floorplan-slice.svg": card_svg("Slice card", "One of four identical 8-bit slices, 4 × 4.5 in, 4 layers", SLICE),
        "floorplan-address.svg": card_svg("Address card", "P, Q, R and the memory address path, 4 × 4.5 in", ADDRESS),
        "floorplan-memory.svg": card_svg("Memory card", "Main memory, MDR, register M copy and read aligner, 4 × 4.5 in", MEMORY),
        "floorplan-control.svg": card_svg("Control card", "The iceFUN with its input muxes and pipeline register, 4 × 4.5 in", CONTROL),
        "floorplan-backplane.svg": backplane_svg(),
    }
    for name, svg in files.items():
        with open(f"{out}/{name}", "w") as fh:
            fh.write(svg)
        print(name)

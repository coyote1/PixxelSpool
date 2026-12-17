# Draws wiring.svg (the wiring of the scale). Run from the repository root: python3 firmware/esphome-scale/wiring.py
W, H = 1000, 700
out = []
a = out.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">')
a(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
a('<text x="30" y="34" font-size="20" font-weight="bold" fill="#1f2328">PixxelSpool-Waage: Verdrahtung CYD (ESP32-2432S028R)</text>')

def box(x, y, w, h, title, sub, fill):
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="#57606a" stroke-width="2"/>')
    a(f'<text x="{x+w/2}" y="{y+26}" font-size="16" font-weight="bold" text-anchor="middle" fill="#1f2328">{title}</text>')
    if sub:
        a(f'<text x="{x+w/2}" y="{y+h-12}" font-size="11" text-anchor="middle" fill="#57606a">{sub}</text>')

def pin(x, y, label, side, note=None, nc=False):
    col = "#8c959f" if nc else "#1f2328"
    a(f'<circle cx="{x}" cy="{y}" r="4" fill="{col}"/>')
    if side == "left":     # label inside the box, right of a pin on the box's left edge... text to the right
        a(f'<text x="{x+10}" y="{y+4}" font-size="12" fill="{col}">{label}</text>')
    else:
        a(f'<text x="{x-10}" y="{y+4}" font-size="12" text-anchor="end" fill="{col}">{label}</text>')
    if note:
        a(f'<text x="{x+12}" y="{y+4}" font-size="10" fill="#cf222e">{note}</text>')

def wire(points, color, width=3):
    d = " ".join(f"{x},{y}" for x, y in points)
    a(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>')

def dot(x, y, color):
    a(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}"/>')

RED, BLK, BLU, YEL, GRN, ORG, WHT = "#d1242f", "#24292f", "#0969da", "#d4a72c", "#1a7f37", "#e16f24", "#8c959f"

# CYD
box(30, 60, 270, 520, "CYD", "ESP32-2432S028R (Rückseite)", "#fff8c5")
for y0, name in ((80, "CN1"), (230, "P3"), (370, "P5")):
    a(f'<rect x="200" y="{y0}" width="100" height="125" rx="6" fill="#ffffff" stroke="#8c959f" stroke-dasharray="4 3"/>')
    a(f'<text x="210" y="{y0+16}" font-size="11" font-weight="bold" fill="#57606a">{name}</text>')
pin(300, 100, "GND", "right"); pin(300, 130, "IO22", "right"); pin(300, 160, "IO27", "right"); pin(300, 190, "3V3", "right")
pin(300, 250, "GND", "right", nc=True); pin(300, 280, "IO35", "right"); pin(300, 310, "IO22", "right", nc=True); pin(300, 340, "IO21", "right", nc=True)
pin(300, 390, "VIN 5V", "right"); pin(300, 420, "TX IO1", "right"); pin(300, 450, "RX IO3", "right", nc=True); pin(300, 480, "GND", "right")
a('<text x="45" y="300" font-size="11" fill="#cf222e">IO21 = Hintergrundbeleuchtung:</text>')
a('<text x="45" y="315" font-size="11" fill="#cf222e">nicht belegen</text>')
a('<text x="45" y="345" font-size="11" fill="#57606a">IO22 an P3 = dieselbe Leitung</text>')
a('<text x="45" y="360" font-size="11" fill="#57606a">wie an CN1 (schon SCL)</text>')
a('<text x="45" y="440" font-size="11" fill="#cf222e">RX IO3 frei lassen</text>')
a('<text x="45" y="455" font-size="11" fill="#57606a">(hängt am USB-Seriell-Chip)</text>')
a('<text x="45" y="490" font-size="11" fill="#57606a">P4 (SPEAK): Lautsprecher 8 Ω</text>')

# PN532
box(570, 60, 190, 160, "PN532 V3", "I2C: SW1 ON, SW2 OFF", "#ddf4ff")
pin(570, 100, "GND", "left"); pin(570, 130, "VCC", "left"); pin(570, 160, "SDA", "left"); pin(570, 190, "SCL", "left")

# HX711
box(570, 290, 190, 170, "HX711", "rotes Modul V1.1, VCC an 3V3", "#dafbe1")
pin(570, 340, "GND", "left"); pin(570, 370, "DO/RX (DT)", "left"); pin(570, 400, "CK/TX (SCK)", "left"); pin(570, 430, "VCC", "left")
pin(760, 340, "OUT+ (E+)", "right"); pin(760, 370, "GND (E−)", "right"); pin(760, 400, "A−", "right"); pin(760, 430, "A+", "right")

# load cell
box(840, 290, 130, 170, "Wägezelle", "3 kg, 4 Drähte", "#f6f8fa")
for y, c, n in ((340, RED, "rot"), (370, BLK, "schwarz"), (400, WHT, "weiß"), (430, "#0969da", "blau/grün")):
    a(f'<circle cx="840" cy="{y}" r="4" fill="{c}"/>')
    a(f'<text x="852" y="{y+4}" font-size="12" fill="#1f2328">{n}</text>')
    wire([(760, y), (840, y)], c)

# wires CYD -> modules
wire([(300, 100), (570, 100)], BLK)                                       # GND -> PN532
wire([(500, 100), (500, 340), (570, 340)], BLK); dot(500, 100, BLK)      # GND -> HX711
wire([(300, 190), (470, 190), (470, 130), (570, 130)], RED)               # 3V3 -> PN532
wire([(470, 190), (470, 430), (570, 430)], RED); dot(470, 190, RED)      # 3V3 -> HX711
wire([(300, 160), (570, 160)], BLU)                                       # IO27 SDA
wire([(300, 130), (420, 130), (420, 205), (540, 205), (540, 190), (570, 190)], YEL)   # IO22 SCL
wire([(300, 280), (440, 280), (440, 370), (570, 370)], GRN)               # IO35 DT
wire([(300, 420), (410, 420), (410, 400), (570, 400)], ORG)               # IO1 SCK

# USB-C socket in the housing wall -> P5
box(570, 490, 190, 120, "USB-C-Buchse", "außen, 5,1 kΩ an CC1/CC2", "#fbefff")
pin(570, 530, "VBUS 5V", "left"); pin(570, 560, "GND", "left")
wire([(300, 390), (390, 390), (390, 530), (570, 530)], "#8250df")        # VIN 5V
wire([(300, 480), (360, 480), (360, 560), (570, 560)], BLK)              # GND
a('<text x="45" y="520" font-size="11" fill="#57606a">P4 nur einstecken, Verstärker</text>')
a('<text x="45" y="535" font-size="11" fill="#57606a">sitzt auf dem CYD</text>')

# legend
ly = 650
items = [("#8250df", "5V"), (RED, "3V3"), (BLK, "GND"), (BLU, "SDA (IO27)"), (YEL, "SCL (IO22)"), (GRN, "DT / DOUT (IO35)"), (ORG, "SCK (IO1 / TX)")]
x = 30
for c, t in items:
    a(f'<line x1="{x}" y1="{ly}" x2="{x+26}" y2="{ly}" stroke="{c}" stroke-width="4"/>')
    a(f'<text x="{x+32}" y="{ly+4}" font-size="12" fill="#1f2328">{t}</text>')
    x += 32 + 7.2 * len(t) + 26
a(f'<text x="30" y="{ly+30}" font-size="11" fill="#57606a">Zeigt die Waage bei mehr Gewicht weniger an: A+ und A− tauschen (weiß/blau). B+ und B− bleiben frei. Graue Pins bleiben frei. Punkte = Verbindung, Kreuzungen ohne Punkt sind nicht verbunden.</text>')
a('</svg>')
open(__import__("pathlib").Path(__file__).with_name("wiring.svg"), "w", encoding="utf-8").write("\n".join(out))

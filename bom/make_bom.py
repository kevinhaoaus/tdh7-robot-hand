"""Costed BOM -> bom/TDH7_BOM.xlsx and bom/TDH7_BOM.csv. Prices: Nov 2026; 'listed' = seen on the supplier page, 'est.' = typical street price.
v2: quantities follow cad/ (forearm_stand.py, housing_routes.py, hand_parts.py, finger.py). Fingertip and drum M2 clamps are gone
(stopper knots). Each redirect block holds a 623VV on a thread-formed M3x12 axle (no nuts) and a captive M5 nut for the barrel
adjuster. Battery and charger are user-supplied ($0 lines)."""
import csv, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
HERE = os.path.dirname(os.path.abspath(__file__))
A = "https://www.amazon.com/s?k="
rows = [
 # cat, item, spec / part no, qty, unit, supplier, link, basis
 ("Actuation","Serial bus servo","Feetech STS3215-C001 7.4 V 19.5 kg·cm (Waveshare ST3215 7.4 V)",7,17.99,"Waveshare","https://www.waveshare.com/st3215-servo.htm","listed $16.99–21.99"),
 ("Electronics","Controller","Waveshare Servo Driver with ESP32 (ESP32-WROOM-32, 6–12 V)",1,15.99,"Waveshare","https://www.waveshare.com/servo-driver-with-esp32.htm","listed $14.97–15.99"),
 ("Electronics","Fingertip force sensor","Alpha MF01A-N-221-A01, 12.7 mm (FSR 402 equivalent; Interlink 402 Short = Pololu #2728 if budget allows)",5,4.50,"Adafruit #166","https://www.adafruit.com/product/166","est. (≈half Interlink price)"),
 ("Electronics","16-bit ADC breakout","ADS1115 module, I²C (0x48 / 0x49 / 0x4A)",3,3.50,"generic",A+"ADS1115+module","est."),
 ("Power","Battery (user-supplied)","2S (7.4 V nominal / 8.4 V full - NEVER 3S) LiPo, >= 2200 mAh, >= 20C, XT60; must fit the 138×47×25 mm bay (params.BATTERY_DIMS). Reference pack: Ovonic 2S 5000 mAh 50C, 132×42×19 mm",1,0.00,"user-supplied","https://www.ovonicshop.com/products/ovonic-7-4v-5000mah-2s1p-50c-lipo-battery-with-xt60-trx-plug","user-supplied (reference pack ≈$27.99)"),
 ("Power","Balance charger (user-supplied)","LiPo balance charger with 2S support (reference: SkyRC e430 class)",1,0.00,"user-supplied",A+"SkyRC+e430","user-supplied (reference ≈$29.99)"),
 ("Power","LiPo safety bag","fire-resistant charge/storage bag",1,7.99,"generic",A+"lipo+safe+bag","est."),
 ("Power","Wall supply","Mean Well GST60A07-P1J 7.5 V 6.67 A, 5.5×2.1 plug",1,21.50,"DigiKey","https://www.digikey.com/en/products/result?keywords=GST60A07-P1J","est."),
 ("Power","Main switch / source select","SPDT ON-OFF-ON rocker ≥15 A (BAT | OFF | DC), 30×22 mm cut-out",1,3.50,"generic",A+"ON-OFF-ON+rocker+switch+20A","est."),
 ("Power","Fuse","inline ATC blade fuse holder 14 AWG + 10 A slow-blow fuses",1,4.00,"generic",A+"inline+ATC+fuse+holder+14awg","est."),
 ("Power","Connectors","XT60 male/female pairs (5-pack)",1,5.99,"generic",A+"XT60+connector+pairs","est."),
 ("Power","Wall-power inlet","5.5×2.5 mm panel jack ≥7 A + 5.5×2.1 mm pigtail for the driver board",1,4.00,"generic",A+"5.5x2.5+panel+mount+dc+jack","est."),
 ("Power","START button","12 mm momentary push button (normally open)",1,1.50,"generic",A+"12mm+momentary+push+button","est."),
 ("Power","Low-voltage latch parts","IRF4905 P-MOSFET, 2N3904, 10 k ×3, 1 k, 100 k, 22 k, 1 µF, 100 nF ×5, 10 k ×5 (FSR)",1,3.00,"generic",A+"IRF4905","est."),
 ("Electronics","Servo hub / perfboard","50×70 perfboard, Molex 5264 3-pin headers ×8, pin headers",1,6.00,"generic",A+"5264+3pin+connector+kit","est."),
 ("Electronics","Wire","silicone 16 AWG red/black 2 m; 28 AWG 4-colour 5 m (FSR pairs)",1,9.00,"generic",A+"16awg+silicone+wire","est."),
 ("Mechanical","PETG filament","1.75 mm, 1 kg spools (≈1.3 kg used incl. waste)",2,19.99,"generic",A+"PETG+filament+1kg","est."),
 ("Mechanical","TPU filament","95A, 1.75 mm, 0.5 kg (≈60 g used)",1,17.99,"generic",A+"TPU+95A+500g","est."),
 ("Mechanical","Tendon","8-strand UHMWPE braid 0.55–0.6 mm, 100 lb, ≥100 m",1,17.99,"generic",A+"100lb+braided+fishing+line+8+strand","est."),
 ("Mechanical","PTFE liner","PTFE tube 1 mm ID × 2 mm OD, 5 m",1,7.99,"generic",A+"PTFE+tube+1mm+ID+2mm+OD","est."),
 ("Mechanical","Cable housing","lined 4 mm shift housing, 3 m (≈1.6 m used: 13 runs of 40–205 mm, cut table in assembly guide §5)",1,15.99,"generic",A+"4mm+shift+cable+housing+3m","est."),
 ("Mechanical","Housing ferrules","4 mm end caps, 30-pack (26 used: 13 housings × 2)",1,5.99,"generic",A+"4mm+housing+ferrule+end+cap","est."),
 ("Mechanical","Tensioning screws","M5×0.8 hollow barrel adjusters with lock ring (10-pack); 13 used, turned by hand through a captive M5 nut in each redirect block",2,8.99,"generic",A+"M5+barrel+adjuster","est."),
 ("Mechanical","M5 nuts","M5 hex nuts DIN 934, 8 AF × 4 mm, 20-pack (13 captive in the redirect-block hex pockets)",1,3.00,"generic",A+"M5+hex+nut","est."),
 ("Mechanical","Redirect bearings","623VV V-groove ball bearing 3×12×4 mm (10-pack); 13 used, one per tendon in the tower redirect blocks",2,8.99,"generic",A+"623VV+V+groove+bearing+3x12x4","est. typical street price (new in v2)"),
 ("Mechanical","Pivot pins","3 mm hardened dowel assortment, needs 3×20 ×5, 3×18 ×4, 3×16 ×6, 3×13 ×4 (top abduction; grind a 3×14 if 3×13 is not in the set), 3×12 ×1, 3×8 ×5, 3×5 ×1 (26 pins; incl. middle lock pin and the 3×5 / 3×8 thumb redirect pins)",1,9.99,"generic",A+"3mm+dowel+pin+assortment","est."),
 ("Mechanical","Small pins","2×5 mm dowels ×3 (spread levers) and 1.5×8 mm ×9 (shaping-spring anchors, file flush: 5.5–8 mm needed)",1,5.99,"generic",A+"2mm+dowel+pins","est."),
 ("Mechanical","Screws","M2 / M2.5 / M3 socket-head + nut + washer assortment (4–20 mm): M3×8 ×20, M3×10 ×6, M3×12 ×17 (12 bearing axles, thread-formed; 4 cover; 1 spread spool centre), M3×16 ×6 (spool centre screws) + 1× M3×12 countersunk DIN 7991 (index_ext axle, flush), optional M3 0.5 mm washers ×26 (bearing shims); M2×3 set screw ×1 (spread bar; add a set-screw pack if the assortment has none), M2.5×6 ×4 (controller); M2×5 countersunk ×28 (spool adaptor discs to horns)",1,12.99,"generic",A+"M2+M3+socket+screw+assortment","est."),
 ("Mechanical","Long M3 screws","M3×30 socket head, 304 SS, ×6 (cap → wrist plate → palm inserts)",1,4.99,"generic",A+"M3x30+socket+head+screw","est. typical street price (new in v2)"),
 ("Mechanical","Heat-set inserts","M3 × 5 mm (OD ≈4.6), 100 pcs (30 used: palm frame 10, cover 2, tower plates 14, stand tray 4)",1,7.99,"generic",A+"M3+heat+set+insert","est."),
 ("Mechanical","Extension springs","3 mm OD, ≈1 N/mm, body ≤ 8 mm (DIP) / ≤ 14 mm (PIP) assortment; 9 used: PIP + DIP ×4 fingers, thumb IP shaping springs",1,8.99,"generic",A+"small+extension+spring+assortment","est."),
 ("Mechanical","Compression springs","assortment incl. 6 mm OD × 20 mm, ≈1 N/mm, ID < 4.9 mm so the ferrule rests on it (6 extensor / thumb-adduct series springs)",1,8.99,"generic",A+"compression+spring+assortment","est."),
 ("Mechanical","Spread return springs","compression spring 2.5 mm OD × 25 mm, ≈0.5 N/mm (10-pack); 2 used",1,5.99,"generic",A+"2.5mm+OD+compression+spring+25mm","est. typical street price (new in v2)"),
 ("Mechanical","Feet","12 mm self-adhesive rubber feet",1,3.99,"generic",A+"12mm+rubber+feet","est."),
 ("Mechanical","Consumables","CA gel, thin CA, zip ties",1,5.99,"generic",A+"CA+glue+gel","est."),
]
wb = Workbook(); ws = wb.active; ws.title = "BOM"
hdr = ["#", "Category", "Item", "Specification / part number", "Qty", "Unit cost (USD)", "Line total (USD)", "Supplier", "Link", "Price basis"]
f = Font(name="Arial", size=10); fb = Font(name="Arial", size=10, bold=True); blue = Font(name="Arial", size=10, color="0000FF")
ws.append(["TDH-7 tendon-driven hand — bill of materials (prices Nov 2026, USD, excl. shipping/tax)"]); ws["A1"].font = Font(name="Arial", size=12, bold=True)
ws.append(["Blue = editable inputs (qty, unit cost). Line totals and budget check are formulas."]); ws["A2"].font = f
ws.append(hdr)
for c in range(1, len(hdr) + 1):
    cell = ws.cell(row=3, column=c); cell.font = fb; cell.fill = PatternFill("solid", fgColor="D9E1F2")
r0 = 4
for i, (cat, it, spec, q, u, sup, link, basis) in enumerate(rows):
    r = r0 + i
    ws.append([i + 1, cat, it, spec, q, u, f"=E{r}*F{r}", sup, link, basis])
    for c in range(1, 11):
        ws.cell(row=r, column=c).font = f
    ws.cell(row=r, column=5).font = blue; ws.cell(row=r, column=6).font = blue
    ws.cell(row=r, column=6).number_format = '$#,##0.00'; ws.cell(row=r, column=7).number_format = '$#,##0.00'
    ws.cell(row=r, column=9).hyperlink = link
rl = r0 + len(rows) - 1
t = rl + 2
labels = [("Electronics + actuation + power subtotal", f'=SUMIF(B{r0}:B{rl},"<>Mechanical",G{r0}:G{rl})'),
          ("Mechanical subtotal", f'=SUMIF(B{r0}:B{rl},"Mechanical",G{r0}:G{rl})'),
          ("TOTAL", f"=SUM(G{r0}:G{rl})"),
          ("Budget cap", 500),
          ("Margin under cap", f"=G{t+3}-G{t+2}"),
          ("Within budget?", f'=IF(G{t+2}<=G{t+3},"YES","NO")'),
          ("Option: 6-DOF build (drop thumb-abduction servo + spool)", f"=G{t+2}-F{r0}"),
          ("Option: Interlink FSR 402 Short (Pololu #2728, ≈$7.95) instead of Alpha", f"=G{t+2}+5*(7.95-F{r0+2})"),
          ("Option: wall-power-only build (no LiPo bag; battery and charger are user-supplied)", f"=G{t+2}-G{r0+4}-G{r0+5}-G{r0+6}")]
for k, (lab, val) in enumerate(labels):
    rr = t + k
    ws.cell(row=rr, column=3, value=lab).font = fb
    c = ws.cell(row=rr, column=7, value=val); c.font = blue if lab == "Budget cap" else fb
    c.number_format = '$#,##0.00'
ws.cell(row=t + 5, column=7).number_format = "General"
ws.cell(row=t + 10, column=3, value="Excluded per spec: tools, printers. Battery and charger are user-supplied ($0). Not included: shipping and sales tax (typically +8–15%). v2 tower hardware (623VV bearings, long M3 screws) and the 2.5 mm spread springs are typical street prices.").font = f
widths = [4, 13, 24, 70, 6, 14, 15, 14, 48, 26]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w
ws.freeze_panes = "A4"
wb.save(os.path.join(HERE, "TDH7_BOM.xlsx"))
with open(os.path.join(HERE, "TDH7_BOM.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(hdr[1:])
    for (cat, it, spec, q, u, sup, link, basis) in rows:
        w.writerow([cat, it, spec, q, f"{u:.2f}", f"{q*u:.2f}", sup, link, basis])
tot = sum(q * u for (_, _, _, q, u, _, _, _) in rows)
print(f"python total check: ${tot:.2f}")

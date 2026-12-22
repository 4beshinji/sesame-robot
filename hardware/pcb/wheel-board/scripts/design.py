"""Sesame Wheel Board: parts, nets and placement. The board and the schematic both come from
this file (make_board.py, make_sch.py). Board mm: X 0 is the front, Y 0 the robot's right."""

W, H = 74.4, 31.8
NOTCH_F, NOTCH_R, NOTCH_Y = 7.4, 66.3, 2.5  # corners cut for the cover's screw posts
HOLES = [(4.6, 4.7), (4.6, 27.1), (69.5, 5.4), (69.5, 26.4)]  # M2

R0402, C0402 = "Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric"
C0603, C0805 = "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
R1206, WIRE = "Resistor_SMD:R_1206_3216Metric", "Connector_Wire:SolderWire-1.5sqmm_1x01_D1.7mm_OD3.9mm"
PH6 = "Connector_JST:JST_PH_B6B-PH-K_1x06_P2.00mm_Vertical"
PH3 = "Connector_JST:JST_PH_B3B-PH-K_1x03_P2.00mm_Vertical"
SOT6, SOD = "Package_TO_SOT_SMD:SOT-23-6", "Diode_SMD:D_SOD-123"

P = {}


def part(ref, value, fp, lcsc, sym, x, y, rot, nets, side="F"):
    P[ref] = dict(value=value, fp=fp, lcsc=lcsc, sym=sym, x=x, y=y, rot=rot, side=side,
                  nets={str(k): v for k, v in nets.items()})


def res(ref, value, lcsc, x, y, rot, a, b, fp=R0402):
    part(ref, value, fp, lcsc, "Device:R", x, y, rot, {1: a, 2: b})


def cap(ref, value, lcsc, x, y, rot, a, b="GND", fp=C0402, sym="Device:C"):
    part(ref, value, fp, lcsc, sym, x, y, rot, {1: a, 2: b})


# --- MCU ---
part("U1", "ESP32-S3-WROOM-1-N16R8", "RF_Module:ESP32-S3-WROOM-1", "C2913202",
     "RF_Module:ESP32-S3-WROOM-1", 13.2, 15.9, 90, {
         1: "GND", 2: "3V3", 3: "EN", 4: "UART_TX", 5: "UART_RX", 6: "IMU_INT", 7: "nFAULT",
         8: "ENC_FL_A", 9: "ENC_FL_B", 10: "ENC_RL_A", 11: "ENC_RL_B", 12: "nSLEEP",
         13: "USB_DN", 14: "USB_DP", 17: "PWM_FL1", 18: "PWM_FL2", 19: "PWM_RL1", 20: "PWM_RL2",
         21: "PWM_FR1", 22: "PWM_FR2", 23: "PWM_RR1", 24: "PWM_RR2", 25: "SDA", 27: "BOOT",
         31: "ENC_RR_A", 32: "ENC_RR_B", 33: "ENC_FR_A", 34: "ENC_FR_B", 35: "SCL", 38: "LED",
         40: "GND", 41: "GND"})
cap("C1", "100nF", "C307331", 8.2, 27.0, 90, "3V3")
cap("C2", "10uF 25V", "C15850", 10.2, 27.6, 90, "3V3", fp=C0805)
res("R1", "10k", "C25744", 12.0, 27.0, 90, "EN", "3V3")
cap("C3", "1uF", "C52923", 13.2, 27.0, 90, "EN")

# --- battery in, reverse protection for the whole board and the UBEC, shunt, UBEC out ---
part("J1", "BAT+", WIRE, "", "Connector_Generic:Conn_01x01", 13.3, 2.9, 0, {1: "VBAT_IN"})
part("Q1", "CSD25402Q3A", "Package_SON:VSON-8_3.3x3.3mm_P0.65mm_NexFET", "C111356",
     "Transistor_FET:CSD25402Q3A", 18.3, 2.9, 0,
     {1: "VBAT_IN", 2: "VBAT_IN", 3: "VBAT_IN", 4: "Q1_G", 5: "VBAT_P"})  # pins 1-3 are the drain
res("R2", "10k", "C25744", 18.3, 5.45, 180, "GND", "Q1_G")
part("RS1", "5m 2W", "Resistor_SMD:R_2512_6332Metric", "C5375417", "Device:R", 24.6, 2.9, 0,
     {1: "VBAT_P", 2: "VM"})
part("J2", "UBEC+", WIRE, "", "Connector_Generic:Conn_01x01", 31.3, 2.9, 0, {1: "VM"})
part("J3", "BAT-", WIRE, "", "Connector_Generic:Conn_01x01", 17.2, 28.9, 0, {1: "GND"})
part("J4", "UBEC-", WIRE, "", "Connector_Generic:Conn_01x01", 22.9, 28.9, 0, {1: "GND"})
part("U4", "INA226", "Package_SO:MSOP-10_3x3mm_P0.5mm", "C49851", "Sensor_Energy:INA226",
     30.3, 8.6, 0, {1: "GND", 2: "GND", 4: "SDA", 5: "SCL", 6: "3V3", 7: "GND", 8: "VM",
                    9: "VM", 10: "VBAT_P"})
cap("C4", "100nF", "C307331", 30.3, 11.2, 0, "3V3")

# --- 3.3 V: battery or USB, SY8120 circuit as on the Distro V3.2 board ---
part("D1", "B5819W", SOD, "C8598", "Device:D_Schottky", 41.5, 11.9, 180, {1: "VL", 2: "VM"})
part("D2", "B5819W", SOD, "C8598", "Device:D_Schottky", 41.4, 19.5, 0, {1: "VL", 2: "VBUS"})
part("U5", "SY8120B1ABC", SOT6, "C88474", "Sesame:SY8120B1ABC", 31.6, 14.6, 0,
     {1: "BST", 2: "GND", 3: "FB", 4: "VL", 5: "VL", 6: "SW"})
cap("C5", "100nF", "C307331", 31.6, 12.4, 0, "BST", "SW")
cap("C6", "10uF 25V", "C15850", 31.6, 17.7, 180, "VL", fp=C0805)
part("L1", "4.7uH", "Inductor_SMD:L_Changjiang_FNR4030S", "C167874", "Device:L", 37.2, 15.3, 0,
     {1: "SW", 2: "3V3"})
cap("C7", "22uF 25V", "C45783", 37.2, 18.7, 180, "3V3", fp=C0805)
res("R3", "45.3k", "C325695", 27.9, 13.6, 90, "FB", "3V3", fp="Resistor_SMD:R_0603_1608Metric")
res("R4", "10k", "C25744", 27.9, 16.3, 90, "GND", "FB")

# --- IMU ---
part("U7", "ICM-42688-P", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "C1850418",
     "Sesame:ICM-42688-P", 42.2, 15.65, 0,
     {1: "GND", 4: "IMU_INT", 5: "3V3", 6: "GND", 7: "GND", 8: "3V3", 9: "GND", 12: "3V3",
      13: "SCL", 14: "SDA"})
cap("C8", "100nF", "C307331", 45.4, 15.8, 90, "3V3")
cap("C9", "2.2uF 16V", "C23630", 45.2, 12.0, 90, "3V3", fp=C0603)
cap("C10", "10nF", "C15195", 42.2, 17.75, 0, "3V3")
res("R5", "4.7k", "C25900", 34.5, 10.4, 0, "SDA", "3V3")
res("R6", "4.7k", "C25900", 34.5, 11.5, 0, "SCL", "3V3")

# --- motor drivers; 0.2 R sets the current limit to 200 mV / 0.2 = 1 A ---
DRV = "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm"


def driver(u, y, rot, a, b, vcp, vint, sa, sb):
    part(u, "DRV8833PWP", DRV, "C50506", "Driver_Motor:DRV8833PWP", 49.6, y, rot, {
        1: "nSLEEP", 2: f"M_{a}1", 3: sa, 4: f"M_{a}2", 5: f"M_{b}2", 6: sb, 7: f"M_{b}1",
        8: "nFAULT", 9: f"PWM_{b}1", 10: f"PWM_{b}2", 11: vcp, 12: "VM", 13: "GND", 14: vint,
        15: f"PWM_{a}2", 16: f"PWM_{a}1", 17: "GND"})


driver("U2", 10.6, 270, "RR", "FR", "VCP2", "VINT2", "IS_RR", "IS_FR")
driver("U3", 21.9, 90, "FL", "RL", "VCP3", "VINT3", "IS_FL", "IS_RL")
for ref, x, y, rot, net in (("RS2", 43.6, 7.9, 0, "IS_FR"), ("RS3", 55.4, 7.9, 180, "IS_RR"),
                            ("RS4", 43.6, 24.6, 0, "IS_FL"), ("RS5", 55.4, 24.6, 180, "IS_RL")):
    res(ref, "0.2 1%", "C2073442", x, y, rot, "GND", net, fp=R1206)
cap("C11", "10nF", "C15195", 47.8, 15.3, 180, "VCP2", "VM")
cap("C12", "2.2uF 16V", "C23630", 54.4, 14.1, 0, "VINT2", fp=C0603)
cap("C13", "10nF", "C15195", 51.5, 16.5, 0, "VCP3", "VM")
cap("C14", "2.2uF 16V", "C23630", 48.9, 16.5, 0, "VINT3", fp=C0603)
cap("C15", "10uF 25V", "C15850", 55.2, 11.0, 0, "VM", fp=C0805)
cap("C16", "10uF 25V", "C15850", 55.2, 21.5, 0, "VM", fp=C0805)
for ref, y, rot in (("C17", 9.3, 90), ("C18", 22.5, 270)):
    cap(ref, "220uF 16V", "C2887273", 61.4, y, rot, "VM", fp="Capacitor_SMD:CP_Elec_6.3x7.7",
        sym="Device:C_Polarized")
res("R7", "10k", "C25744", 54.4, 16.0, 0, "nSLEEP", "GND")
res("R8", "10k", "C25744", 54.4, 17.2, 0, "nFAULT", "3V3")

# --- wheel connectors on the bottom, pin order of the usual N20 encoder boards ---
for ref, x, y, w in (("J5", 37.6, 3.0, "FR"), ("J6", 52.7, 3.0, "RR"), ("J7", 37.6, 28.8, "FL"),
                     ("J8", 52.7, 28.8, "RL")):
    part(ref, f"WHEEL {w}", PH6, "C131342", "Connector_Generic:Conn_01x06", x, y, 0,
         {1: f"M_{w}1", 2: "GND", 3: f"ENC_{w}_A", 4: f"ENC_{w}_B", 5: "3V3", 6: f"M_{w}2"}, "B")
part("J9", "HOST UART", PH3, "C131339", "Connector_Generic:Conn_01x03", 28.5, 28.9, 0,
     {1: "GND", 2: "HOST_RX", 3: "HOST_TX"}, "B")
res("R12", "330", "C25104", 39.8, 22.9, 90, "HOST_RX", "UART_TX")
res("R13", "330", "C25104", 39.8, 25.1, 90, "HOST_TX", "UART_RX")

# --- USB, buttons, LED ---
part("J10", "TYPE-C-31-M-12", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948",
     "Connector:USB_C_Receptacle_USB2.0_16P", 70.7, 15.9, 90, {
         **{k: "GND" for k in ("A1", "A12", "B1", "B12", "SH")},
         **{k: "VBUS" for k in ("A4", "A9", "B4", "B9")},
         "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN"})
part("U6", "USBLC6-2SC6", SOT6, "C7519", "Power_Protection:USBLC6-2SC6", 61.4, 15.9, 0,
     {1: "USB_DP", 2: "GND", 3: "USB_DN", 4: "USB_DN", 5: "VBUS", 6: "USB_DP"})
res("R9", "5.1k", "C25905", 66.6, 9.6, 0, "CC1", "GND")
res("R10", "5.1k", "C25905", 66.6, 22.0, 0, "CC2", "GND")
BTN = "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A"
part("SW1", "BOOT", BTN, "C318884", "Switch:SW_Push", 30.0, 23.6, 90, {1: "BOOT", 2: "GND"})
part("SW2", "RESET", BTN, "C318884", "Switch:SW_Push", 36.0, 23.6, 90, {1: "EN", 2: "GND"})
res("R11", "1k", "C11702", 66.4, 23.3, 0, "LED", "LED_A")
part("LED1", "RED", "LED_SMD:LED_0603_1608Metric", "C2286", "Device:LED", 66.0, 25.6, 90,
     {1: "GND", 2: "LED_A"})

# --- copper areas: net, layer, outline ---
ZONES = [
    ("GND", "In1.Cu", None), ("GND", "F.Cu", None), ("GND", "B.Cu", None),
    ("3V3", "In2.Cu", [(0.4, 2.9), (7.8, 2.9), (7.8, 0.4), (36.0, 0.4), (36.0, 11.6), (40.2, 11.6),
                       (40.2, 31.4), (7.8, 31.4), (7.8, 28.9), (0.4, 28.9)]),
    ("VM", "In2.Cu", [(36.4, 0.4), (65.9, 0.4), (65.9, 31.4), (40.6, 31.4), (40.6, 11.2),
                      (36.4, 11.2)]),
    ("VBAT_IN", "F.Cu", [(11.2, 0.5), (17.25, 0.5), (17.25, 3.5), (15.7, 3.5), (15.7, 4.7),
                         (11.2, 4.7)]),
    ("VBAT_P", "F.Cu", [(17.65, 0.5), (21.6, 0.5), (21.6, 4.9), (17.65, 4.9)]),
    ("VM", "F.Cu", [(27.6, 0.5), (36.4, 0.5), (36.4, 5.2), (40.9, 5.2), (40.9, 9.5), (34.6, 9.5),
                    (34.6, 5.1), (27.6, 5.1)]),
]
EP = [(x, y) for x in (-1.9, 1.9) for y in (-0.9, 0.0, 0.9)]  # beside the paste of the drivers
VIAS = {"VM": [(x, y) for x in (36.8, 37.7, 38.6, 39.5) for y in (6.4, 7.3, 8.2)],
        "GND": [(49.6 + x, y + c) for x, y in EP for c in (10.6, 21.9)]
        + [(15.66 + x, 17.4 + y) for x in (-0.9, 0.0, 0.9) for y in (-0.9, 0.0, 0.9)]}
# INA226 sense taps on the inner edges of the shunt pads, away from the current
KELVIN = {"VBAT_P": ("U4.10", (22.1, 3.6)), "VM": ("U4.9", (27.1, 3.6))}
SOLID = {"J10": ("A1", "A12", "B1", "B12"), "R2": ("1",)}  # no thermal relief
# text, side, x, y, size, angle
PINS = ("M1", "G", "A", "B", "3V", "M2")
TEXT = [("BAT+", "B", 13.3, 6.2, 1.0, 0), ("UBEC+", "B", 31.3, 6.2, 1.0, 0),
        ("BAT-", "B", 17.0, 25.6, 1.0, 0), ("UBEC-", "B", 23.0, 25.6, 1.0, 0),
        ("BAT+", "F", 9.6, 1.6, 0.8, 0), ("BOOT", "F", 30.0, 19.2, 0.8, 0),
        ("RST", "F", 36.0, 28.4, 0.8, 0), ("HOST", "B", 30.5, 24.2, 1.0, 0),
        ("G", "B", 28.5, 25.6, 0.8, 0), ("RX", "B", 30.5, 25.6, 0.8, 0),
        ("TX", "B", 32.5, 25.6, 0.8, 0), ("Sesame Wheel Board v1", "B", 48, 15.9, 1.5, 0)]
for _x in (37.6, 52.7):
    for _y, _n in ((7.3, "R"), (24.5, "L")):
        TEXT += [(s, "B", _x + 2 * i, _y, 0.8, 0) for i, s in enumerate(PINS)]
        TEXT.append((("F" if _x < 40 else "R") + _n, "B", _x + 5, _y + (1.9 if _y < 10 else -1.9),
                     1.5, 0))
WIDTH = {"M_": 0.4, "IS_": 0.4, "VL": 0.5, "VM": 0.4, "3V3": 0.2, "VBUS": 0.4, "SW": 0.6,
         "GND": 0.2, "VCP": 0.2, "VINT": 0.2}


def width(net):
    return next((w for k, w in WIDTH.items() if net.startswith(k)), 0.15)

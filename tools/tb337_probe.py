#!/usr/bin/env python3
"""Essai des commandes Topband trouvées dans BMS_TOOL V3.37 (voir docs/bms-tool-337.md).

Lecture seule : aucune commande d'écriture n'est envoyée.
  0xFB  type de BMS (HD20.01, HD35.01, CN20.01...)
  0x73  données agrégées du parallèle (toute la banque, vue par le maître)
  0x74  protocole onduleur réglé dans le BMS (lecture : DATA = 55)
  0x83  les 10 registres de paramètres ajoutés en 3.37 (124, 157-158, 170-172, 272-275)
  0x83  registre 68 (protocole onduleur sur un BMS CN20.01)

Arrêter le collecteur avant (un bus RS485 n'accepte qu'un maître) :
  sudo systemctl stop mlb-collector
  .venv/bin/python tools/tb337_probe.py --device /dev/ttyUSB2
  sudo systemctl start mlb-collector

Chaque trame envoyée et reçue est affichée en hexadécimal : copier toute la sortie pour l'analyse.
"""
import argparse
import time

import serial
from MapleLeafBeaver import MapleLeafBeaver as MLB

INVERTERS = ["Défaut", "Deye", "PYLONTECH", "Growatt", "Pengcheng", "GOODWE", "Victron", "Sofarsolar",
             "SMA", "Riyueyuan", "SOL-ARK", "SRNE", "Must", "SOROTEC", "BLUESUM", "LUXPOWERTEK"]

# (registre de départ, [(nom, unité, diviseur), ...]) : registres contigus lus en un bloc
NEW_REGISTERS = [
    (124, [("Courant effectif", "A", 100)]),
    (157, [("Tension de pleine charge", "mV", 1), ("Courant de pleine charge", "A", 100)]),
    (170, [("Protection écart de température", "°C", 10), ("Tension de veille faible capacité", "mV", 1),
           ("Délai de veille faible capacité", "min", 1)]),
    (272, [("Protection pleine charge cellule", "mV", 1), ("Retour pleine charge cellule", "mV", 1),
           ("Protection pleine charge pack", "V", 100), ("Retour pleine charge pack", "V", 100)]),
    (68, [("Registre 68 (protocole onduleur si CN20.01, sinon seuil de température)", "brut", 1)]),
]


def send(device, baudrate, pack, cmd, data, timeout):
    """Envoie une trame et renvoie (statut, payload) ou None. Affiche TX et RX bruts."""
    frame = MLB.tb_frame(pack, cmd, bytes(data))
    print(f"  TX {frame.hex(' ').upper()}")
    with serial.serial_for_url(device, baudrate) as s:
        s.timeout = timeout
        s.reset_input_buffer()
        s.write(frame)
        head = s.read(4)
        rsp = head + (s.read(head[3] + 3) if len(head) == 4 else b"")
    print(f"  RX {rsp.hex(' ').upper() or '(rien)'}")
    if len(head) < 4 or len(rsp) != head[3] + 7 or rsp[0] != MLB.TB_SOI or rsp[-1] != MLB.TB_EOI:
        print("  -> pas de réponse ou réponse incomplète")
        return None
    if MLB.tb_checksum(rsp[:-3]) != rsp[-3] * 256 + rsp[-2]:
        print("  -> somme de contrôle fausse")
        return None
    status = rsp[4]
    if status != 0:
        print(f"  -> le BMS refuse (statut 0x{status:02X})")
    return status, rsp[5:-3]


def u16(b, i):
    return b[i] * 256 + b[i + 1]


def s16(b, i):
    v = u16(b, i)
    return v - 0x10000 if v & 0x8000 else v


def decode_parallel(p):
    """Décodage de la réponse 0x73, comme Protocol.ReadParallelData de BMS_TOOL 3.37."""
    i = 0
    out = []

    def take(n):
        nonlocal i
        r = i
        i += n
        return r

    def temp(j):
        return (u16(p, j) - 2731) / 10

    def idx(j):
        return f"pack {p[j]} / n° {p[j + 1]}"

    out.append(("Version", p[take(1)]))
    out.append(("Packs en parallèle", p[take(1)]))
    out.append(("Tension (V)", u16(p, take(2)) / 100))
    out.append(("Courant (A)", s16(p, take(2)) / 10))
    out.append(("Capacité de conception (Ah)", u16(p, take(2)) / 10))
    out.append(("Capacité pleine (Ah)", u16(p, take(2)) / 10))
    out.append(("Capacité restante (Ah)", u16(p, take(2)) / 10))
    out.append(("SOC (%)", u16(p, take(2)) / 100))
    out.append(("SOH (%)", u16(p, take(2)) / 100))
    out.append(("Limite courant de charge (A)", u16(p, take(2)) / 10))
    out.append(("Limite tension de charge (V)", u16(p, take(2)) / 100))
    out.append(("Limite courant de décharge (A)", u16(p, take(2)) / 10))
    out.append(("Limite tension de décharge (V)", u16(p, take(2)) / 100))
    out.append(("Cellule max (mV)", u16(p, take(2))))
    out.append(("Cellule min (mV)", u16(p, take(2))))
    out.append(("Où est la cellule max", idx(take(2))))
    out.append(("Où est la cellule min", idx(take(2))))
    for name in ("cellules", "ambiante", "MOSFET"):
        out.append((f"Temp. {name} max (°C)", temp(take(2))))
        out.append((f"Temp. {name} min (°C)", temp(take(2))))
        out.append((f"Où est la temp. {name} max", idx(take(2))))
        out.append((f"Où est la temp. {name} min", idx(take(2))))
    out.append(("Cycles max", u16(p, take(2))))
    out.append(("Cycles moyens", u16(p, take(2))))
    for k, v in out:
        print(f"    {k:32s} {v}")
    if len(p) > i:
        print(f"    (octets en plus, non décodés : {p[i:].hex(' ').upper()})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", default="/dev/ttyUSB2")
    ap.add_argument("--baudrate", type=int, default=9600)
    ap.add_argument("--pack", type=lambda s: int(s, 0), default=0, help="adresse du pack (0 = maître)")
    ap.add_argument("--timeout", type=float, default=0.6)
    a = ap.parse_args()

    def run(title, cmd, data):
        print(f"\n== {title} (commande 0x{cmd:02X})")
        try:
            r = send(a.device, a.baudrate, a.pack, cmd, data, a.timeout)
        except Exception as e:
            print(f"  -> erreur du port série : {e}")
            r = None
        time.sleep(0.2)
        return r

    r = run("Type de BMS", 0xFB, [])
    if r and r[0] == 0:
        name = r[1].replace(b"\x00", b"").decode("ascii", "replace")
        print(f"  -> {name!r}")

    r = run("Données du parallèle", 0x73, [])
    if r and r[0] == 0:
        try:
            decode_parallel(r[1])
        except IndexError:
            print(f"  -> réponse plus courte que prévu ({len(r[1])} octets) : décodage incomplet")

    r = run("Protocole onduleur", 0x74, [0x55])
    if r and r[0] == 0 and r[1]:
        n = r[1][0]
        print(f"  -> index {n} : {INVERTERS[n] if n < len(INVERTERS) else 'inconnu'}")

    for start, regs in NEW_REGISTERS:
        n = len(regs)
        r = run(f"Registres {start} à {start + n - 1}", 0x83, [start >> 8, start & 0xFF, 0, n])
        if r and r[0] == 0:
            p = r[1]
            if len(p) < 1 + 2 * n:
                print("  -> réponse trop courte")
                continue
            for k, (name, unit, div) in enumerate(regs):
                raw = u16(p, 1 + 2 * k)
                val = raw / div if div != 1 else raw
                print(f"    {start + k:3d} {name:45s} {val} {unit}  (brut {raw})")


if __name__ == "__main__":
    main()

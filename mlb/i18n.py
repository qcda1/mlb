"""French translation of the MapleLeaf BMS web pages.

The pages are written in English; t(text) returns the French text when the page is shown in French.
Texts that come from the BMS (alarms, history events, states) go through tr(), which also handles
the "Cell 4: over-voltage alarm" patterns written by the collector.
"""

import re

FR = {
    # ---- navigation and common
    "Overview": "Vue d'ensemble", "Pack detail": "Détail d'un pack", "Parameters": "Paramètres",
    "History": "Historique", "read": "lu à", "Print / PDF": "Imprimer / PDF", "Export CSV": "Exporter CSV",
    "Master pack: read from its BMS.": "Pack maître : lu dans son BMS.",
    "Label": "Étiquette",
    "From packs.json: in a chain, only the master pack (address 0) can be identified over RS485.":
        "Tiré de packs.json : dans une chaîne, seul le pack maître (adresse 0) peut être identifié par RS485.",
    "In a chain, only the master pack (address 0) can be identified over RS485. Add this pack to packs.json to show its serial here.":
        "Dans une chaîne, seul le pack maître (adresse 0) peut être identifié par RS485. Ajoutez ce pack à packs.json pour afficher son numéro de série ici.",
    "Settings of the master BMS (pack 0), read {t}. In a chain, the other packs cannot be read over RS485.":
        "Réglages du BMS maître (pack 0), lus {t}. Dans une chaîne, les autres packs ne peuvent pas être lus par RS485.",
    "Read-only": "Lecture seule", "Main": "Principal", "Language": "Langue",
    "Data is not up to date.": "Les données ne sont pas à jour.",
    # ---- mlb bureau (Settings page)
    "Settings": "Réglages", "Check the connection in Settings.": "Vérifiez le branchement dans les Réglages.",
    "Connection": "Branchement", "Serial port": "Port série",
    "Automatic (recommended)": "Automatique (recommandé)",
    "Automatic: every port is tried with a reading of pack 0 (42H).":
        "Automatique : chaque port est essayé par une lecture du pack 0 (42H).",
    "Searching for the battery bank…": "Recherche de la banque de batteries…",
    "Reading on {d}": "Lecture sur {d}", "packs answering: {p}": "packs qui répondent : {p}",
    "No battery bank found.": "Aucune banque de batteries trouvée.",
    "Ports tried: {p}. New try every {s} s.": "Ports essayés : {p}. Nouvel essai toutes les {s} s.",
    "No serial port on this computer. Plug in the USB-RS485 adapter.":
        "Aucun port série sur cet ordinateur. Branchez l'adaptateur USB-RS485.",
    "Check that the adapter is plugged in, that its driver is installed and that the cable goes to the Link IN of the master pack (address 0).":
        "Vérifiez que l'adaptateur est branché, que son pilote est installé et que le câble va au Link IN du pack maître (adresse 0).",
    "Search again": "Chercher de nouveau", "Save": "Enregistrer", "Saved.": "Enregistré.",
    "Port not found": "port absent",
    "Data": "Données", "Keep readings for": "Garder les lectures pendant", "days": "jours",
    "Reading period": "Période de lecture", "seconds": "secondes",
    "Data folder": "Dossier des données",
    "Pack labels: put a packs.json file in this folder.": "Étiquettes des packs : placez un fichier packs.json dans ce dossier.",
    "About": "À propos", "Version": "Version",
    "mlb only reads the batteries: it never writes to the BMS.": "mlb ne fait que lire les batteries : il n'écrit jamais dans les BMS.",
    "This account cannot open the serial port {p}.": "Ce compte ne peut pas ouvrir le port série {p}.",
    "The account is already in the {g} group: log out and log in again (or restart the computer).":
        "Le compte est déjà dans le groupe {g} : fermez la session et rouvrez-la (ou redémarrez l'ordinateur).",
    "On Linux the account must be in the {g} group. Give access with the button below (the system asks for your password), then log out and log in again.":
        "Sous Linux, le compte doit faire partie du groupe {g}. Donnez l'accès avec le bouton ci-dessous (le système demande votre mot de passe), puis fermez la session et rouvrez-la.",
    "Or in a terminal:": "Ou dans un terminal :", "Give access to the serial port": "Donner l'accès au port série",
    "Access given.": "Accès donné.", "Access not given:": "Accès non donné :",
    "Log out and log in again (or restart the computer) for it to take effect.":
        "Fermez la session et rouvrez-la (ou redémarrez l'ordinateur) pour qu'il prenne effet.",
    "Quit mlb": "Quitter mlb", "Quit": "Quitter", "Stop mlb (reading stops too)": "Arrêter mlb (la lecture s'arrête aussi)",
    "mlb stops by itself {m} minutes after the last page is closed, or with Quit.":
        "mlb s'arrête de lui-même {m} minutes après la fermeture de la dernière page, ou avec Quitter.",
    "Log": "Journal", "Show the log": "Voir le journal", "mlb is stopped. You can close this page.": "mlb est arrêté. Vous pouvez fermer cette page.",
    "Last reading": "Dernière lecture", "Check the collector:": "Vérifiez le collecteur :",
    "Printed": "Imprimé le", "Pack": "Pack", "packs": "packs",
    "Active alarms": "Alarmes actives", "not answering": "ne répond pas",
    "started": "début", "ended": "fin", "None": "Aucune", "normal": "normale",
    # ---- overview
    "Bank overview": "Vue d'ensemble de la banque", "Battery bank": "Banque de batteries",
    "page refreshes every 30 s": "page rafraîchie toutes les 30 s",
    "State of charge": "État de charge", "Remaining": "Restant", "of": "sur",
    "Bank voltage": "Tension de la banque", "spread {v} V between packs": "écart de {v} V entre les packs",
    "Current · power": "Courant · puissance", "charging": "en charge", "discharging": "en décharge", "idle": "au repos",
    "Alarms": "Alarmes", "All clear": "Tout est normal", "no alarm, protection or fault": "aucune alarme, protection ou défaut",
    "{n} active": "{n} active(s)", "see the banner above": "voir le bandeau ci-dessus",
    "Not answering": "Ne répond pas", "Charging": "En charge", "Discharging": "En décharge", "Idle": "Au repos",
    "SOC": "SOC", "Voltage": "Tension", "Current": "Courant", "Cycles · SOH": "Cycles · SOH",
    "Cell spread": "Écart des cellules", "Temperature": "Température",
    "Sources: Pylontech 42H and 44H, read every {s} s by the collector.":
        "Sources : Pylontech 42H et 44H, lues toutes les {s} s par le collecteur.",
    # ---- pack
    "Choose pack": "Choisir le pack", "Read": "Lu le",
    "This pack did not answer the last reading. Values below are from {t}.":
        "Ce pack n'a pas répondu à la dernière lecture. Les valeurs ci-dessous datent du {t}.",
    "Remaining / full": "Restant / plein", "SOH": "SOH", "Cycles": "Cycles",
    "Cell voltages": "Tensions des cellules", "max": "max", "min": "min", "cell": "cellule", "spread": "écart",
    "Scale {lo}–{hi} mV.": "Échelle {lo}–{hi} mV.",
    "Balancing starts at {v} mV with a {d} mV spread.": "L'équilibrage démarre à {v} mV avec un écart de {d} mV.",
    "Temperatures": "Températures", "Cell 1": "Cellule 1", "Cell 2": "Cellule 2", "Cell 3": "Cellule 3",
    "Cell 4": "Cellule 4", "Balancing": "Équilibrage", "Ambient": "Ambiante", "MOSFET": "MOSFET",
    "Charging stops below {c} °C (cells). Heater on at {on} °C, off at {off} °C.":
        "La charge s'arrête sous {c} °C (cellules). Chauffage en marche à {on} °C, arrêté à {off} °C.",
    "Status": "État", "Alarms, protections, faults": "Alarmes, protections, défauts",
    "Protections": "Protections", "Faults": "Défauts", "Cells": "Cellules", "Sensors": "Sondes",
    "abnormal": "anormal", "{n} normal": "{n} normales", "Recent events": "Événements récents",
    "Identification": "Identification", "Pack serial": "Série du pack", "BMS serial": "Série du BMS",
    "BMS maker": "Fabricant du BMS", "Battery maker": "Fabricant de la batterie", "Made": "Fabriqué le",
    "The packs of this bank report the same serial numbers: they are told apart by address.":
        "Les packs de cette banque ont les mêmes numéros de série : on les distingue par leur adresse.",
    "Not read yet.": "Pas encore lu.",
    # ---- parameters
    "BMS parameters": "Paramètres du BMS",
    "Parameters not read yet: the collector reads them at start, then every 6 hours.":
        "Paramètres pas encore lus : le collecteur les lit au démarrage, puis toutes les 6 heures.",
    "All {n} packs have identical settings ({k} values compared). Read {t}.":
        "Les {n} packs ont des réglages identiques ({k} valeurs comparées). Lus le {t}.",
    "{n} setting(s) differ between packs: highlighted below (values of pack 0 shown, hover for the others). Read {t}.":
        "{n} réglage(s) diffèrent entre les packs : surlignés ci-dessous (valeurs du pack 0, survolez pour les autres). Lus le {t}.",
    "Alarm": "Alarme", "Recovery": "Retour", "Protect": "Protection", "Delay": "Délai", "not set": "non réglé",
    "Source: Topband command 83H. Writing parameters is deliberately not offered.":
        "Source : commande Topband 83H. L'écriture des paramètres n'est volontairement pas offerte.",
    "Voltage ": "Tension", "Cell temperature": "Température des cellules",
    "Ambient, MOSFET, balancing temperature": "Température ambiante, MOSFET, équilibrage",
    "Balancing, heater, capacity, recovery": "Équilibrage, chauffage, capacité, réarmement",
    "Cell over": "Surtension cellule", "Cell under": "Sous-tension cellule",
    "Pack over": "Surtension pack", "Pack under": "Sous-tension pack",
    "Charge over": "Surintensité en charge", "Charge over, level 2": "Surintensité en charge, niveau 2",
    "Discharge over": "Surintensité en décharge", "Discharge over, level 2": "Surintensité en décharge, niveau 2",
    "Charge, low": "Charge, basse", "Charge, high": "Charge, haute",
    "Discharge, low": "Décharge, basse", "Discharge, high": "Décharge, haute",
    "Ambient charge, low": "Ambiante en charge, basse", "Ambient charge, high": "Ambiante en charge, haute",
    "Ambient discharge, low": "Ambiante en décharge, basse", "Ambient discharge, high": "Ambiante en décharge, haute",
    "MOSFET, high": "MOSFET, haute", "Balancing, high": "Équilibrage, haute",
    "Balancing start / stop": "Équilibrage début / fin",
    "Balancing spread start / stop": "Écart d'équilibrage début / fin",
    "Heater on / off": "Chauffage marche / arrêt", "Heater charge-enable voltage": "Tension d'activation du chauffage",
    "Charge / float voltage per cell": "Tension de charge / d'entretien par cellule",
    "Design capacity": "Capacité nominale", "Low capacity alarm / recovery": "Alarme de capacité basse / retour",
    "Smart intermittent charge": "Charge intermittente intelligente",
    "Charge protection auto-recovery": "Réarmement auto, protection en charge",
    "Discharge protection auto-recovery": "Réarmement auto, protection en décharge",
    "Short-circuit auto-recovery": "Réarmement auto, court-circuit",
    "Cell failure spread / recovery": "Écart de cellule défaillante / retour",
    "MOSFET failure cell voltage, charge / discharge": "Défaillance MOSFET, tension cellule, charge / décharge",
    "MOSFET failure pack voltage, charge / discharge": "Défaillance MOSFET, tension pack, charge / décharge",
    "Charge current limit": "Limite du courant de charge", "Function config 1 / 2": "Configuration des fonctions 1 / 2",
    # ---- history
    "Choose history": "Choisir l'historique", "BMS history · pack 0": "Historique du BMS · pack 0",
    "Bank events · all packs": "Événements de la banque · tous les packs",
    "Only pack 0 answers history requests on this bus. These events are pack 0's own (one pack's voltage and current), not the whole bank's. {n} records, read {t}.":
        "Seul le pack 0 répond aux demandes d'historique sur ce bus. Ces événements sont ceux du pack 0 (tension et courant d'un seul pack), pas de toute la banque. {n} enregistrements, lus le {t}.",
    "Filter events": "Filtrer les événements", "All": "Tous", "Recoveries": "Retours", "Info": "Info",
    "Protection": "Protection", "Time": "Heure", "Event": "Événement", "Pack V": "Pack V", "Current A": "Courant A",
    "Remaining Ah": "Restant Ah", "SOC %": "SOC %", "Cell max": "Cell. max", "Cell min": "Cell. min",
    "Spread mV": "Écart mV", "State": "État",
    "Newest first. Records without a valid date in the BMS have no time. Source: Topband commands 04H, 01H, 03H.":
        "Plus récents en premier. Les enregistrements sans date valide dans le BMS n'ont pas d'heure. Source : commandes Topband 04H, 01H, 03H.",
    "Alarms, protections, faults and lost communication seen by the collector on every pack, since it started. Times are local.":
        "Alarmes, protections, défauts et pertes de communication vus par le collecteur sur chaque pack depuis son démarrage. Heures locales.",
    "No event yet.": "Aucun événement pour l'instant.",
    "Link": "Communication", "Fault": "Défaut", "Cell": "Cellule", "Temp": "Température",
}

# Texts from the BMS: states, alarms, protections, faults (get_alarms) and history events (get_history)
FR_BMS = {
    "AFE power supply fault": "Défaut d'alimentation de l'AFE",
    "Ambient charge temperature protection": "Protection de température ambiante en charge",
    "Ambient discharge temperature protection": "Protection de température ambiante en décharge",
    "Ambient over-temperature alarm": "Alarme de température ambiante haute",
    "Ambient over-temperature protection": "Protection de température ambiante haute",
    "Ambient under-temperature alarm": "Alarme de température ambiante basse",
    "Ambient under-temperature protection": "Protection de température ambiante basse",
    "Anti-spark enabled": "Anti-étincelles activé", "Anti-theft lock": "Verrou antivol",
    "Balancing over-temperature alarm": "Alarme de température d'équilibrage haute",
    "Balancing over-temperature protection": "Protection de température d'équilibrage haute",
    "Battery over-temperature protection": "Protection de température batterie haute",
    "Battery pack failure": "Défaillance du pack",
    "Battery under-temperature protection": "Protection de température batterie basse",
    "Cell charge temperature protection": "Protection de température cellule en charge",
    "Cell damaged": "Cellule endommagée",
    "Cell discharge temperature protection": "Protection de température cellule en décharge",
    "Cell extreme over-temperature protection": "Protection de température cellule extrême",
    "Cell over-temperature alarm": "Alarme de température cellule haute",
    "Cell overvoltage alarm": "Alarme de surtension cellule",
    "Cell overvoltage protection": "Protection de surtension cellule",
    "Cell under-temperature alarm": "Alarme de température cellule basse",
    "Cell undervoltage alarm": "Alarme de sous-tension cellule",
    "Cell undervoltage protection": "Protection de sous-tension cellule",
    "Cell voltage difference alarm": "Alarme d'écart de tension des cellules",
    "Cell voltage difference protection": "Protection d'écart de tension des cellules",
    "Charge MOSFET driver fault": "Défaut du pilote du MOSFET de charge",
    "Charge MOSFET failure": "Défaillance du MOSFET de charge",
    "Charge MOSFET forced off": "MOSFET de charge forcé à l'arrêt", "Charge MOSFET on": "MOSFET de charge activé",
    "Charge current limit on": "Limitation du courant de charge active",
    "Charge over-temperature alarm": "Alarme de température haute en charge",
    "Charge over-temperature protection": "Protection de température haute en charge",
    "Charge overcurrent alarm": "Alarme de surintensité en charge",
    "Charge overcurrent lockout": "Verrouillage pour surintensité en charge",
    "Charge overcurrent protection": "Protection de surintensité en charge",
    "Charge under-temperature alarm": "Alarme de température basse en charge",
    "Charge under-temperature protection": "Protection de température basse en charge",
    "Charger connected": "Chargeur branché", "Charger fault": "Défaut du chargeur",
    "Charger match enabled": "Appariement du chargeur activé", "Charging": "En charge",
    "Communication module failure": "Défaillance du module de communication",
    "Current sensor failure": "Défaillance du capteur de courant", "DTU power off": "DTU hors tension",
    "Discharge MOSFET driver fault": "Défaut du pilote du MOSFET de décharge",
    "Discharge MOSFET failure": "Défaillance du MOSFET de décharge",
    "Discharge MOSFET forced off": "MOSFET de décharge forcé à l'arrêt",
    "Discharge MOSFET on": "MOSFET de décharge activé",
    "Discharge over-temperature alarm": "Alarme de température haute en décharge",
    "Discharge over-temperature protection": "Protection de température haute en décharge",
    "Discharge overcurrent 1 protection": "Protection de surintensité en décharge 1",
    "Discharge overcurrent 2 protection": "Protection de surintensité en décharge 2",
    "Discharge overcurrent alarm": "Alarme de surintensité en décharge",
    "Discharge overcurrent lockout": "Verrouillage pour surintensité en décharge",
    "Discharge under-temperature alarm": "Alarme de température basse en décharge",
    "Discharge under-temperature protection": "Protection de température basse en décharge",
    "Discharging": "En décharge", "Fire event alarm": "Alarme d'incendie",
    "Full charge calibration enabled": "Étalonnage à pleine charge activé", "Fully charged": "Pleinement chargé",
    "Gyroscope fault": "Défaut du gyroscope", "Heater on": "Chauffage en marche", "Low SOC alarm": "Alarme de SOC bas",
    "Low capacity protection": "Protection de capacité basse",
    "MOSFET over-temperature alarm": "Alarme de température MOSFET haute",
    "MOSFET over-temperature protection": "Protection de température MOSFET haute",
    "Pack overvoltage alarm": "Alarme de surtension du pack", "Pack overvoltage protection": "Protection de surtension du pack",
    "Pack undervoltage alarm": "Alarme de sous-tension du pack",
    "Pack undervoltage protection": "Protection de sous-tension du pack",
    "Pack voltage abnormal": "Tension du pack anormale", "Pre-charge MOSFET on": "MOSFET de précharge activé",
    "Reverse polarity protection": "Protection d'inversion de polarité", "Short-circuit lockout": "Verrouillage pour court-circuit",
    "Short-circuit protection": "Protection de court-circuit", "Smart intermittent charging": "Charge intermittente intelligente",
    "Supply voltage abnormal": "Tension d'alimentation anormale", "Temperature sensor failure": "Défaillance d'une sonde de température",
    # history events not listed above
    "Timed record": "Enregistrement périodique", "Charging started": "Début de charge", "Charging ended": "Fin de charge",
    "Discharging started": "Début de décharge", "Discharging ended": "Fin de décharge",
    "Charge current alarm": "Alarme de courant de charge", "Discharge current alarm": "Alarme de courant de décharge",
    "Charge current protection": "Protection de courant de charge", "Discharge current protection": "Protection de courant de décharge",
    "Cell temperature protection": "Protection de température cellule", "Cell fault alarm": "Alarme de cellule défaillante",
    "Current limiting module fault": "Défaut du module de limitation de courant", "Charge MOSFET fault": "Défaut du MOSFET de charge",
    "Discharge MOSFET fault": "Défaut du MOSFET de décharge", "Ambient temperature protection": "Protection de température ambiante",
    "Smart intermittent charging started": "Début de charge intermittente intelligente",
    "Smart intermittent charging stopped": "Fin de charge intermittente intelligente",
    "NTC fault": "Défaut de sonde NTC", "Heater started": "Chauffage démarré", "Heater stopped": "Chauffage arrêté",
    "LCD fault": "Défaut de l'afficheur", "System fault": "Défaut du système", "Low capacity alarm": "Alarme de capacité basse",
    "Current sensor fault": "Défaut du capteur de courant", "AC overvoltage fault": "Défaut de surtension CA",
    "Current limiting module on": "Module de limitation de courant activé",
    "Current limiting module off": "Module de limitation de courant désactivé", "BMS status record": "Enregistrement d'état du BMS",
    # cell and sensor states
    "under-voltage alarm": "alarme de sous-tension", "over-voltage alarm": "alarme de surtension", "fault": "défaut",
    "under-voltage protection": "protection de sous-tension", "over-voltage protection": "protection de surtension",
    "below lower limit": "sous la limite basse", "above upper limit": "au-dessus de la limite haute",
    "Pack not answering": "Le pack ne répond pas",
}


def make_t(lang):
    """Return t(text, **values) for the page language."""
    def t(text, **kw):
        s = FR.get(text, FR_BMS.get(text, text)) if lang == "fr" else text
        return s.format(**kw) if kw else s
    return t


def make_tr(lang):
    """Return tr(text) for texts coming from the BMS or the collector."""
    def tr(text):
        if lang != "fr" or not text:
            return text
        if text in FR_BMS:
            return FR_BMS[text]
        m = re.fullmatch(r"(.*) recovery", text)  # history: "<event> recovery"
        if m and m.group(1) in FR_BMS:
            return "Retour : " + FR_BMS[m.group(1)][0].lower() + FR_BMS[m.group(1)][1:]
        m = re.fullmatch(r"(Cell|Sensor) (\d+): (.*)", text)  # collector: "Cell 4: over-voltage alarm"
        if m:
            return f"{'Cellule' if m.group(1) == 'Cell' else 'Sonde'} {m.group(2)} : {FR_BMS.get(m.group(3), m.group(3))}"
        m = re.fullmatch(r"Undefined (\d+)", text)
        if m:
            return f"Non défini {m.group(1)}"
        return text
    return tr

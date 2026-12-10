import network

import einstellungen

# "training": lädt nur training.py, Bedienung im REPL
MODUS = "sortieren"

if MODUS == "training":
    import training
else:
    # ohne WLAN beim Start kein Protokoll bis zum Neustart, sonst wartet jede Perle aufs Timeout
    if einstellungen.SORTIERUNG_LOGGEN and not network.WLAN(network.STA_IF).isconnected():
        einstellungen.SORTIERUNG_LOGGEN = False
        print("Kein WLAN: Sortierung wird bis zum Neustart nicht protokolliert")
    import sorter

    sorter.doSorting()

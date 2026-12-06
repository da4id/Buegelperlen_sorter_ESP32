# Vorlage: kopieren nach boot.py und WLAN-Zugang eintragen.
# boot.py ist in .gitignore und kommt nicht ins Repository.
import time

import network
import webrepl

WLAN_SSID = 'mein-wlan'
WLAN_PASSWORT = 'mein-passwort'
WARTEZEIT_S = 15  # danach ohne WLAN weiter, sortieren geht auch offline

sta_if = network.WLAN(network.STA_IF)
if not sta_if.isconnected():
    print('connecting to network...')
    sta_if.active(True)
    sta_if.connect(WLAN_SSID, WLAN_PASSWORT)
    start = time.ticks_ms()
    while not sta_if.isconnected() and time.ticks_diff(time.ticks_ms(), start) < WARTEZEIT_S * 1000:
        time.sleep_ms(200)

try:
    sta_if.config(pm=sta_if.PM_NONE)  # WLAN-Energiesparmodus aus, sonst sporadische Timeouts
except (AttributeError, ValueError):
    pass  # ältere Firmware

if sta_if.isconnected():
    print('network config:', sta_if.ifconfig())
else:
    print('kein WLAN nach', WARTEZEIT_S, 's, weiter ohne Netz')
webrepl.start()

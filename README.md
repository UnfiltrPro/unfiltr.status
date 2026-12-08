# unfiltr.status

Prüft alle 5 Minuten die Health-Endpunkte von unfiltr.pro (Liste in `endpoints.txt`).
Fällt einer 3-mal hintereinander aus, wird ein Issue mit Label `ausfall` geöffnet und eine Mail an info@unfiltr.pro geschickt.
Ist alles wieder erreichbar, wird das Issue geschlossen und eine Entwarnung gemailt.

Benötigtes Secret: `SMTP_PASSWORD` (Passwort des Postfachs info@unfiltr.pro).
Testmail: Actions → Uptime-Check → Run workflow → „Testmail senden“.

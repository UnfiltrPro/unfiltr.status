#!/usr/bin/env python3
"""Baut die Alarm-Mail (Text + HTML im UNFILTERED.-Look) und schreibt sie nach stdout.

Aufruf: mail.py <art> <datei-mit-zeilen>
  art: ausfall | ok | test
  Zeilen: "Name (URL, HTTP 000)" je Zeile, darf leer sein.
Umgebung: SMTP_USER, ALERT_TO, LAUF_URL
"""
import html, os, sys
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

ROT, CREME, GRAU = "#FF343F", "#F5F2EE", "#777777"
ARTEN = {
    "ausfall": dict(farbe=ROT, status="Ausfall",
                    titel="unfiltr.pro nicht erreichbar",
                    betreff="AUSFALL: unfiltr.pro nicht erreichbar",
                    text="Diese Endpunkte antworten seit drei Versuchen nicht mit HTTP 200:"),
    "ok": dict(farbe=CREME, status="Wieder erreichbar",
               titel="Alles wieder online",
               betreff="Wieder OK: unfiltr.pro erreichbar",
               text="Alle Endpunkte antworten wieder mit HTTP 200."),
    "test": dict(farbe=GRAU, status="Testmail",
                 titel="Die Alarm-Mails kommen an",
                 betreff="Test: Uptime-Alarm unfiltr.pro",
                 text="Das ist eine Testmail des Uptime-Checks."),
}

def main():
    art = ARTEN[sys.argv[1]]
    zeilen = [z.strip() for z in Path(sys.argv[2]).read_text().splitlines() if z.strip()]
    lauf = os.environ.get("LAUF_URL", "")
    zeit = datetime.now(timezone.utc).strftime("%d.%m.%Y, %H:%M UTC")

    # Text-Fassung
    text = art["text"] + "\n\n"
    if zeilen:
        text += ("Aktuell nicht erreichbar:\n" if sys.argv[1] == "test" else "") + "\n".join("- " + z for z in zeilen) + "\n\n"
    text += f"Lauf: {lauf}\n"

    # HTML-Fassung
    liste = ""
    if zeilen:
        punkte = "".join(
            f'<tr><td style="padding:10px 0;border-bottom:1px solid #2a2a2a;font-family:Arial,Helvetica,sans-serif;'
            f'font-size:14px;color:#F5F2EE;"><span style="color:{art["farbe"]};">&#9679;</span>&nbsp; {html.escape(z)}</td></tr>'
            for z in zeilen)
        liste = ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
                 f'style="margin-top:16px;border-top:1px solid #2a2a2a;">{punkte}</table>')
    vorlage = (Path(__file__).parent / "mail-template.html").read_text()
    ersetzen = {
        "{{TITEL}}": html.escape(art["titel"]), "{{STATUS}}": art["status"], "{{FARBE}}": art["farbe"],
        "{{TEXT}}": html.escape(art["text"]), "{{ZEILEN}}": liste, "{{LAUF}}": html.escape(lauf, quote=True),
        "{{ZEIT}}": zeit, "{{VORSCHAU}}": html.escape(art["text"]),
    }
    for k, v in ersetzen.items():
        vorlage = vorlage.replace(k, v)

    m = EmailMessage()
    absender = os.environ["SMTP_USER"]
    m["From"] = f"UNFILTERED. Uptime <{absender}>"
    m["To"] = os.environ["ALERT_TO"]
    m["Subject"] = art["betreff"]
    m["Date"] = formatdate(localtime=False)
    m["Message-ID"] = make_msgid(domain=absender.split("@")[-1])
    m.set_content(text)
    m.add_alternative(vorlage, subtype="html")
    sys.stdout.write(m.as_string())

if __name__ == "__main__":
    main()

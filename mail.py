#!/usr/bin/env python3
"""Baut die Uptime-Mail (Text + HTML im UNFILTERED.-Look) und schreibt sie nach stdout.

Aufruf: mail.py <art> <status-datei>
  art: ausfall | ok | test
  status-datei: je Zeile "Name|URL|HTTP-Code|1 oder 0" (1 = erreichbar)
Umgebung: SMTP_USER, ALERT_TO, LAUF_URL, VERLAUF_URL, SEIT (ISO-Zeit des Ausfallbeginns, optional)
"""
import html, os, sys
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
ARTEN = {
    "ausfall": dict(band="#FF343F", band_text="#090909", band_klein="#090909", status="Störung",
                    titel="unfiltr.pro ist teilweise nicht erreichbar",
                    betreff="Störung: {n} von {m} Diensten nicht erreichbar",
                    text="Die Überwachung hat eine Störung festgestellt. Mindestens ein Dienst antwortet seit drei Versuchen nicht mehr korrekt."),
    "ok": dict(band="#090909", band_text="#F5F2EE", band_klein="#FF343F", status="Behoben",
               titel="Alle Dienste wieder erreichbar",
               betreff="Behoben: alle Dienste von unfiltr.pro wieder erreichbar",
               text="Die Störung ist behoben. Alle überwachten Dienste antworten wieder normal."),
    "test": dict(band="#090909", band_text="#F5F2EE", band_klein="#777777", status="Testmeldung",
                 titel="Benachrichtigungen funktionieren",
                 betreff="Test: Statusmeldungen von unfiltr.pro",
                 text="Dies ist eine Testmeldung. Sie zeigt den aktuellen Zustand aller überwachten Dienste."),
}

def zeit(dt):
    return dt.astimezone(BERLIN).strftime("%d.%m.%Y, %H:%M Uhr")

def dauer(von, bis):
    minuten = max(1, round((bis - von).total_seconds() / 60))
    std, mi = divmod(minuten, 60)
    return f"{std} Std. {mi} Min." if std else f"{mi} Min."

def main():
    schluessel = sys.argv[1]
    art = ARTEN[schluessel]
    dienste = []
    for z in Path(sys.argv[2]).read_text().splitlines():
        if z.strip():
            name, url, code, ok = (z.split("|") + ["", "", ""])[:4]
            dienste.append(dict(name=name, url=url, code=code, ok=ok == "1"))
    gestoert = [d for d in dienste if not d["ok"]]
    jetzt = datetime.now(timezone.utc)
    seit = os.environ.get("SEIT")
    seit = datetime.fromisoformat(seit.replace("Z", "+00:00")) if seit else None
    lauf, verlauf = os.environ.get("LAUF_URL", ""), os.environ.get("VERLAUF_URL", "")

    def statustext(d):
        return "Erreichbar" if d["ok"] else f"Nicht erreichbar (HTTP {d['code']})"

    # Details
    details = [("Zeitpunkt", zeit(jetzt))]
    if schluessel == "ausfall":
        details.append(("Betroffen", f"{len(gestoert)} von {len(dienste)} Diensten"))
    if schluessel == "ok" and seit:
        details += [("Störung seit", zeit(seit)), ("Dauer", dauer(seit, jetzt))]

    # Text-Fassung
    text = art["text"] + "\n\n"
    text += "\n".join(f"{d['name']}: {statustext(d)} – {d['url']}" for d in dienste) + "\n\n"
    text += "\n".join(f"{k}: {v}" for k, v in details) + "\n\n"
    text += f"Prüfprotokoll: {lauf}\nAusfall-Verlauf: {verlauf}\n"

    # HTML-Fassung
    zeilen = ""
    for d in dienste:
        farbe = "#090909" if d["ok"] else "#FF343F"
        punkt = "#090909" if d["ok"] else "#FF343F"
        zeilen += (
            '<tr><td style="padding:13px 0;border-bottom:1px solid #D9D4CC;font-family:Arial,Helvetica,sans-serif;">'
            f'<div style="font-size:14px;font-weight:bold;color:#090909;">{html.escape(d["name"])}</div>'
            f'<div style="font-size:12px;color:#777777;">{html.escape(d["url"].removeprefix("https://"))}</div></td>'
            '<td align="right" style="padding:13px 0;border-bottom:1px solid #D9D4CC;font-family:Arial,Helvetica,sans-serif;'
            f'font-size:13px;font-weight:bold;color:{farbe};white-space:nowrap;">'
            f'<span style="color:{punkt};">&#9679;</span>&nbsp;{html.escape(statustext(d))}</td></tr>')
    det = "".join(
        f'<tr><td style="padding:{"14px" if i == 0 else "4px"} 18px {"14px" if i == len(details) - 1 else "4px"} 18px;'
        'font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#777777;width:120px;">' + html.escape(k) + '</td>'
        f'<td style="padding:{"14px" if i == 0 else "4px"} 18px {"14px" if i == len(details) - 1 else "4px"} 0;'
        'font-family:Arial,Helvetica,sans-serif;font-size:13px;color:#090909;">' + html.escape(v) + '</td></tr>'
        for i, (k, v) in enumerate(details))

    vorlage = (Path(__file__).parent / "mail-template.html").read_text()
    ersetzen = {
        "{{TITEL}}": html.escape(art["titel"]), "{{STATUS}}": art["status"],
        "{{BAND}}": art["band"], "{{BAND_TEXT}}": art["band_text"], "{{BAND_KLEIN}}": art["band_klein"],
        "{{TEXT}}": html.escape(art["text"]), "{{ZEILEN}}": zeilen, "{{DETAILS}}": det,
        "{{LAUF}}": html.escape(lauf, quote=True), "{{VERLAUF}}": html.escape(verlauf, quote=True),
        "{{VORSCHAU}}": html.escape(art["text"]),
    }
    for k, v in ersetzen.items():
        vorlage = vorlage.replace(k, v)

    m = EmailMessage()
    absender = os.environ["SMTP_USER"]
    m["From"] = f"UNFILTERED. Status <{absender}>"
    m["To"] = os.environ["ALERT_TO"]
    m["Subject"] = art["betreff"].format(n=len(gestoert), m=len(dienste))
    m["Date"] = formatdate(localtime=False)
    m["Message-ID"] = make_msgid(domain=absender.split("@")[-1])
    m.set_content(text)
    m.add_alternative(vorlage, subtype="html")
    sys.stdout.write(m.as_string())

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Baut die Uptime-Mail (Text + HTML im UNFILTERED.-Look) und schreibt sie nach stdout.

Aufruf: mail.py <art> <status-datei>
  art: ausfall | ok | test
  status-datei: je Zeile "Name|URL|HTTP-Code|1 oder 0" (1 = erreichbar)
Umgebung: SMTP_USER, ALERT_TO, LAUF_URL, VERLAUF_URL, BILDER_URL, SEIT (ISO-Zeit des Ausfallbeginns, optional)
"""
import html, os, sys
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
# Basis-URL der Symbole; der Workflow setzt sie auf den Commit des Laufs
BILDER = os.environ.get("BILDER_URL", "https://raw.githubusercontent.com/UnfiltrPro/unfiltr.status/main/assets").rstrip("/")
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

    # HTML-Fassung – Signature Edition V3
    esc = html.escape
    accent = {"ausfall":"#FF343F", "ok":"#477454", "test":"#999999"}[schluessel]
    accent_text = {"ausfall":"#B5222C", "ok":"#477454", "test":"#666666"}[schluessel]
    pulse = {"ausfall":"offline", "ok":"online", "test":"neutral"}[schluessel]
    label = {"ausfall":"ACTIVE INCIDENT", "ok":"ALL SYSTEMS OPERATIONAL", "test":"SYSTEM TEST"}[schluessel]
    titel = {"ausfall":"Dienstunterbrechung erkannt.", "ok":"Alle Systeme wieder online.", "test":"Benachrichtigungen funktionieren."}[schluessel]
    n, total = len(gestoert), len(dienste)
    ml, mv, mh = ("BETROFFENE DIENSTE", f"{n:02}", "Handlungsbedarf") if schluessel == "ausfall" else (("AUSFALLDAUER", dauer(seit, jetzt), "Störung behoben") if schluessel == "ok" and seit else ("PRÜFINTERVALL", "05 MIN", "Automatische Prüfung"))
    zeilen = ""
    for d in dienste:
        c, dot, status = ("#477454", "online", "Operational") if d["ok"] else ("#B5222C", "offline", "Offline")
        name = d["name"].lower()
        icon = "server" if "api" in name else "activity" if "monitor" in name else "globe"
        zeilen += f'''<tr><td style="padding:13px 0;border-bottom:1px solid #D9D4CC"><table role="presentation" cellspacing="0" cellpadding="0"><tr><td style="padding-right:10px"><img src="cid:{icon}" width="36" height="36" alt=""></td><td style="font-size:14px;font-weight:bold;overflow-wrap:anywhere">{esc(d['name'])}<br><span style="font-size:11px;font-weight:normal;color:#666">{esc(d['url'].removeprefix('https://'))}</span></td></tr></table></td><td align="right" style="padding:13px 0;border-bottom:1px solid #D9D4CC;font-size:12px;color:{c};font-weight:bold"><img src="cid:{dot}" width="18" height="18" alt="" style="vertical-align:middle"> {status}<br><span style="font-weight:normal;color:#666">{esc('HTTP '+d['code'] if d['code'] else 'Kein HTTP-Code')}</span></td></tr>'''
    event = {"ausfall":"Service disruption", "ok":"Service recovery", "test":"Notification test"}[schluessel]
    det = "".join(f'<tr><td style="padding:10px 14px;border-bottom:1px solid #D9D4CC;font-size:12px;color:#666">{esc(k)}</td><td align="right" style="padding:10px 14px;border-bottom:1px solid #D9D4CC;font-size:12px">{esc(v)}</td></tr>' for k,v in [("Ereignis",event),*details,("Quelle","Automated Monitoring")])
    bar = '<table role="presentation" width="100%" cellspacing="2" cellpadding="0"><tr>' + ''.join(f'<td style="height:4px;background:{"#477454" if i < total-n else "#FF343F"};font-size:0">&nbsp;</td>' for i in range(total)) + '</tr></table>' if total else ''
    actions = ''
    if lauf: actions += f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:24px;background:#090909"><tr><td><a href="{esc(lauf,quote=True)}" style="display:block;padding:16px;color:#F5F2EE;text-decoration:none;font-size:14px;font-weight:bold">Prüfprotokoll öffnen &#8599;</a></td></tr></table>'
    if verlauf: actions += f'<p style="text-align:center;font-size:12px"><a style="color:#090909" href="{esc(verlauf,quote=True)}">Ausfall-Verlauf ansehen</a></p>'
    vorlage = (Path(__file__).parent / "mail-template.html").read_text()
    values = dict(TITEL=esc(titel), STATUS=label, ACCENT=accent, ACCENT_TEXT=accent_text, PULSE=pulse, DATUM=jetzt.astimezone(BERLIN).strftime("%d.%m.%Y"), TEXT=esc(art["text"]), VORSCHAU=esc(art["text"]), ANZAHL_OK=f"{total-n:02}", ANZAHL=f"{total:02}", BALKEN=bar, METRIK_LABEL=ml, METRIK=esc(mv), METRIK_HINT=mh, ZEILEN=zeilen, DETAILS=det, AKTIONEN=actions, JAHR=str(jetzt.astimezone(BERLIN).year))
    import re
    vorlage = re.sub(r"\{\{([A-Z_]+)\}\}", lambda match: values[match.group(1)], vorlage)
    # Symbole per URL aus dem öffentlichen Repo laden (keine Anhänge)
    vorlage = re.sub(r'src="cid:([a-z]+)"', lambda mt: f'src="{BILDER}/{mt.group(1)}.{"gif" if mt.group(1) in ("online", "offline", "neutral") else "png"}"', vorlage)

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

"""Seed the public demo with German household paperwork.

Generates about fifty letters a German household keeps (tax assessments,
insurance, health insurer, bills, Kfz papers, bank statements, rental and
work documents), runs them through the normal ingest pipeline, then stores
each document's category, title, amounts and sender through the normal
extraction service.

The demo runs without an LLM, so extraction is fed the ground truth this
script wrote into each PDF instead of a model's answer. Everything after that
(search index, kind filters, result rows) is the real app.

All senders, people, addresses and reference numbers are fictional. The rows
shown on the marketing site (website/src/pages/index.astro) are among these
documents, with the same senders, dates and amounts.

Environment:
    MYMEMEX_DATABASE__PATH  database to (re)create, as for the app
    DEMO_DOCS_DIR           where the PDFs go (default /var/lib/mymemex/demo_docs)
"""

from __future__ import annotations

import asyncio
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fpdf import FPDF

from mymemex.config import load_config
from mymemex.intelligence.llm_client import LLMClient
from mymemex.processing.pipeline import handle_new_file, task_worker
from mymemex.services.extraction import ExtractionService
from mymemex.storage.database import get_session, init_database
from mymemex.storage.repositories import DocumentRepository, TagRepository

DOCS_DIR = Path(os.environ.get("DEMO_DOCS_DIR", "/var/lib/mymemex/demo_docs"))

# ── The household ────────────────────────────────────────────────────────────
NAMES = "Jonas und Miriam Brandt"
JONAS = "Jonas Brandt"
MIRIAM = "Miriam Brandt"
STREET = "Lindenweg 14"
CITY = "34567 Nordstadt"
OLD_STREET = "Kastanienallee 7"  # rented flat until mid-2022
OLD_CITY = "34561 Nordstadt"

# ── Fictional senders ────────────────────────────────────────────────────────
FINANZAMT = ("Finanzamt Nordstadt", "Am Schlossplatz 3 · 34560 Nordstadt")
HANSE = ("Hanse Krankenkasse", "Hafenstraße 40 · 20457 Hansestadt")
ELBE = ("Elbe Versicherung AG", "Elbuferweg 12 · 21001 Elbstadt")
NORDLICHT = ("Nordlicht Versicherung", "Leuchtturmstraße 5 · 24100 Kielhafen")
RHEINLAND = ("Rheinland Versicherung", "Rheinallee 88 · 50001 Rheinstadt")
SPARKASSE = ("Stadtsparkasse Nordstadt", "Marktplatz 1 · 34560 Nordstadt")
STADTWERKE = ("Stadtwerke Nordstadt GmbH", "Energiestraße 2 · 34562 Nordstadt")
FUNKWELLE = ("Funkwelle Kommunikation GmbH", "Postfach 4411 · 34500 Nordstadt")
HAUPTZOLLAMT = ("Hauptzollamt Nordstadt", "Zollhof 9 · 34560 Nordstadt")
STADT = ("Stadt Nordstadt · Steueramt", "Rathausplatz 1 · 34560 Nordstadt")
KRAMER = ("Hausverwaltung Kramer & Söhne", "Gartenstraße 21 · 34561 Nordstadt")
BRUECKNER = ("Brückner Logistik GmbH", "Industriering 30 · 34570 Nordstadt-Ost")
AUTOHAUS = ("Autohaus Weber GmbH", "Ringstraße 101 · 34565 Nordstadt")
PRUEFSTELLE = ("Prüfstelle Nord e.V.", "Werkstattweg 4 · 34565 Nordstadt")
ZAHNARZT = ("Zahnarztpraxis Dr. Lehmann", "Lindenplatz 2 · 34567 Nordstadt")
ELEKTRO = ("Elektro Fischer GmbH", "Handwerkerhof 6 · 34566 Nordstadt")

POLICY_KFZ = "KH-2291-7741"
POLICY_HAUSRAT = "518-22093"
POLICY_HAFTPFLICHT = "PH-40-118562"
POLICY_GEBAEUDE = "WG-7730-0415"
STNR = "StNr. 041/233/50817"
IBAN = "DE00 3456 0000 0012 3456 78"  # DE00 never passes the checksum
VERSNR = "H 512 448 903"


# ── Formatting ───────────────────────────────────────────────────────────────
def eur(value: float) -> str:
    """1284.0 → '1.284,00 EUR' (as printed on German letters)."""
    whole, frac = f"{abs(value):,.2f}".split(".")
    return f"{'-' if value < 0 else ''}{whole.replace(',', '.')},{frac} EUR"


def dmy(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}.{m}.{y}"


# ── Document model ───────────────────────────────────────────────────────────
# A page is a list of blocks: a str is a paragraph, ("h", text) a bold line,
# ("t", [(label, value), ...]) a two-column table.
Block = str | tuple


@dataclass
class Doc:
    file: str
    title: str
    sender: tuple[str, str]
    date: str  # ISO; the date printed on the letter
    category: str  # extraction vocabulary: tax, insurance, medical, ...
    subject: str
    pages: list[list[Block]]
    amounts: list[tuple[str, float]] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)
    frequency: str = "one-time"
    period: str | None = None
    summary: str | None = None
    tags: list[str] = field(default_factory=list)
    to: tuple[str, str, str] = (NAMES, STREET, CITY)

    def truth(self) -> dict[str, Any]:
        """What a good extraction model would answer for this document."""
        return {
            "title": self.title,
            "document_date": self.date,
            "category": self.category,
            "amounts": [{"label": l, "value": v, "currency": "EUR"} for l, v in self.amounts],
            "entities": [{"type": "organization", "name": self.sender[0]}]
            + [{"type": "reference", "value": r} for r in self.refs],
            "document_frequency": self.frequency,
            "time_period": self.period,
            "confidence": 0.95,
        }


def closing(sender: str) -> str:
    return f"Mit freundlichen Grüßen\n{sender}"


# ── The archive ──────────────────────────────────────────────────────────────
def tax_assessments() -> list[Doc]:
    # Income tax assessed per year. Must match taxYears on the marketing site.
    years = [
        (2020, "2021-08-17", 4912.40, 61840.00, 46210.00, ("refund", 412.15)),
        (2021, "2022-07-28", 5230.10, 64190.00, 48035.00, ("refund", 655.80)),
        (2022, "2023-09-12", 5488.00, 67320.00, 49880.00, ("back_payment", 318.00)),
        (2023, "2024-08-06", 5876.25, 70410.00, 52115.00, ("refund", 942.60)),
        (2024, "2025-09-03", 6102.80, 72950.00, 53690.00, ("refund", 1284.00)),
    ]
    docs = []
    for year, issued, tax, income, taxable, (kind, diff) in years:
        result = (
            f"Erstattung: {eur(diff)}. Der Betrag wird auf das Konto {IBAN} überwiesen."
            if kind == "refund"
            else f"Nachzahlung: {eur(diff)}. Bitte zahlen Sie den Betrag bis zum {dmy(issued[:4] + '-10-15')}."
        )
        vorsorge = round(3800 + (year - 2020) * 290, 0)
        docs.append(
            Doc(
                file=f"Einkommensteuerbescheid_{year}.pdf",
                title=f"Einkommensteuerbescheid {year}",
                sender=FINANZAMT,
                date=issued,
                category="tax",
                subject=f"Bescheid für {year} über Einkommensteuer, Solidaritätszuschlag und Kirchensteuer",
                pages=[
                    [
                        f"{STNR} · Zusammenveranlagung",
                        f"Der Bescheid ist nach § 165 Abs. 1 AO teilweise vorläufig. Die Steuer für das Jahr {year} wird wie folgt festgesetzt:",
                        ("t", [
                            ("Einkommensteuer", eur(tax)),
                            ("Solidaritätszuschlag", eur(0)),
                            ("Kirchensteuer", eur(0)),
                            ("Summe", eur(tax)),
                        ]),
                        result,
                    ],
                    [
                        ("h", "Berechnung der Besteuerungsgrundlagen"),
                        ("t", [
                            ("Einkünfte aus nichtselbständiger Arbeit (Ehemann)", eur(income * 0.56)),
                            ("Einkünfte aus nichtselbständiger Arbeit (Ehefrau)", eur(income * 0.44)),
                            ("Gesamtbetrag der Einkünfte", eur(income)),
                            ("Sonderausgaben", eur(income - taxable - vorsorge)),
                            ("Zu versteuerndes Einkommen", eur(taxable)),
                        ]),
                    ],
                    [
                        ("h", "Erläuterungen"),
                        f"Vorsorgeaufwendungen (Versicherungen): {eur(vorsorge)}. Beiträge zur Kranken- und Pflegeversicherung wurden laut elektronischer Übermittlung berücksichtigt.",
                        "Handwerkerleistungen nach § 35a EStG wurden anerkannt, soweit Rechnung und unbare Zahlung nachgewiesen sind.",
                    ],
                    [
                        ("h", "Rechtsbehelfsbelehrung"),
                        "Der Bescheid kann mit dem Einspruch angefochten werden. Der Einspruch ist beim Finanzamt Nordstadt schriftlich einzureichen oder elektronisch zu übermitteln. Die Frist für die Einlegung des Einspruchs beträgt einen Monat.",
                        closing(FINANZAMT[0]),
                    ],
                ],
                amounts=[(kind, diff), ("income_tax", tax), ("taxable_income", taxable)],
                refs=[STNR],
                frequency="yearly",
                period=str(year),
                summary=f"Einkommensteuer {year} festgesetzt auf {eur(tax)}; {'Erstattung' if kind == 'refund' else 'Nachzahlung'} {eur(diff)}.",
                tags=[f"steuer-{year}"],
            )
        )
    return docs


def lohnsteuer() -> list[Doc]:
    out = []
    for year, gross, lst in ((2023, 39420.00, 5112.80), (2024, 40860.00, 5390.40), (2025, 42310.00, 5641.20)):
        out.append(
            Doc(
                file=f"Lohnsteuerbescheinigung_{year}.pdf",
                title=f"Ausdruck der elektronischen Lohnsteuerbescheinigung {year}",
                sender=BRUECKNER,
                date=f"{year + 1}-01-22",
                category="tax",
                subject=f"Lohnsteuerbescheinigung für {year}",
                to=(JONAS, STREET, CITY),
                pages=[[
                    f"Steuer-ID 47 118 905 312 · Personalnummer 20417 · Steuerklasse 4",
                    ("t", [
                        ("Bruttoarbeitslohn", eur(gross)),
                        ("Einbehaltene Lohnsteuer", eur(lst)),
                        ("Solidaritätszuschlag", eur(0)),
                        ("Arbeitnehmeranteil Rentenversicherung", eur(gross * 0.093)),
                        ("Arbeitnehmeranteil Krankenversicherung", eur(gross * 0.0815)),
                    ]),
                    "Diese Bescheinigung wurde elektronisch an die Finanzverwaltung übermittelt. Bitte bewahren Sie sie für Ihre Steuererklärung auf.",
                ]],
                amounts=[("gross_pay", gross), ("wage_tax", lst)],
                refs=["Personalnummer 20417"],
                frequency="yearly",
                period=str(year),
                tags=[f"steuer-{year}"],
            )
        )
    return out


def health() -> list[Doc]:
    docs = []
    for year, total, issued in ((2023, 3986.40, "2024-01-16"), (2024, 4122.72, "2025-01-15"), (2025, 4318.56, "2026-01-14")):
        docs.append(
            Doc(
                file=f"Hanse_Beitragsbescheinigung_{year}.pdf",
                title=f"Beitragsbescheinigung {year}",
                sender=HANSE,
                date=issued,
                category="medical",
                subject=f"Bescheinigung über gezahlte Beiträge {year}",
                to=(MIRIAM, STREET, CITY),
                pages=[
                    [
                        f"Versichertennummer {VERSNR}",
                        f"Sehr geehrte Frau Brandt,\nhiermit bescheinigen wir Ihnen die im Jahr {year} gezahlten Beiträge zur Kranken- und Pflegeversicherung in Höhe von {eur(total)}.",
                        ("t", [
                            ("Krankenversicherung (Basis)", eur(total * 0.81)),
                            ("Pflegeversicherung", eur(total * 0.19)),
                            ("Gesamt", eur(total)),
                        ]),
                        "Die Daten wurden elektronisch an Ihr Finanzamt übermittelt. Sie können diese Bescheinigung für Ihre Steuererklärung (Vorsorgeaufwendungen) verwenden.",
                    ],
                    [
                        ("h", "Hinweise"),
                        "Wahltarife und Zusatzversicherungen sind in dieser Bescheinigung nicht enthalten. Bei Fragen erreichen Sie uns unter der Nummer auf Ihrer Versichertenkarte.",
                        closing(HANSE[0]),
                    ],
                ],
                amounts=[("contributions", total)],
                refs=[VERSNR],
                frequency="yearly",
                period=str(year),
                summary=f"Beiträge zur Kranken- und Pflegeversicherung {year}: {eur(total)}.",
                tags=[f"steuer-{year}"],
            )
        )
    docs += [
        Doc(
            file="Hanse_Bonusprogramm_2024.pdf",
            title="Bonusprogramm · Gutschrift 2024",
            sender=HANSE, date="2025-03-04", category="medical",
            subject="Ihre Bonusprämie für 2024",
            to=(MIRIAM, STREET, CITY),
            pages=[[
                "Sehr geehrte Frau Brandt,\nfür Ihre Vorsorgeuntersuchungen und Ihre Mitgliedschaft im Sportverein schreiben wir Ihnen eine Bonusprämie gut.",
                ("t", [("Bonusprämie", eur(120)), ("Auszahlung auf Konto", IBAN)]),
                closing(HANSE[0]),
            ]],
            amounts=[("bonus", 120.00)], refs=[VERSNR], period="2024",
        ),
        Doc(
            file="Hanse_Zusatzbeitrag_2026.pdf",
            title="Anpassung des Zusatzbeitrags ab 2026",
            sender=HANSE, date="2025-12-02", category="medical",
            subject="Ihr Beitrag ab 1. Januar 2026",
            to=(MIRIAM, STREET, CITY),
            pages=[[
                "Sehr geehrte Frau Brandt,\nder Verwaltungsrat hat den Zusatzbeitrag zur Krankenversicherung ab 01.01.2026 auf 2,9 Prozent festgelegt.",
                "Sie haben deshalb ein Sonderkündigungsrecht bis zum 31.01.2026. Ihr Arbeitgeber berücksichtigt den neuen Beitrag automatisch.",
                closing(HANSE[0]),
            ]],
            refs=[VERSNR], period="2026",
        ),
        Doc(
            file="Zahnarzt_Rechnung_2024-11.pdf",
            title="Zahnarztrechnung · Professionelle Zahnreinigung",
            sender=ZAHNARZT, date="2024-11-19", category="medical",
            subject="Rechnung Nr. 2024-1187",
            to=(JONAS, STREET, CITY),
            pages=[[
                "Behandlung am 05.11.2024 · Privatleistung nach GOZ",
                ("t", [
                    ("GOZ 1040 Professionelle Zahnreinigung (28 Zähne)", eur(98.84)),
                    ("GOZ 4050 Entfernung harter Beläge", eur(12.40)),
                    ("Material", eur(6.36)),
                    ("Rechnungsbetrag", eur(117.60)),
                ]),
                f"Bitte überweisen Sie den Betrag bis zum 10.12.2024 auf das Konto der Praxis. Diese Leistung ist keine Leistung der gesetzlichen Krankenversicherung.",
            ]],
            amounts=[("invoice_total", 117.60)], refs=["Rechnung 2024-1187"], period="2024-11",
        ),
    ]
    return docs


def insurance() -> list[Doc]:
    return [
        Doc(
            file="Elbe_Wohngebaeude_Versicherungsschein_2022.pdf",
            title="Wohngebäudeversicherung · Versicherungsschein",
            sender=ELBE, date="2022-06-24", category="insurance",
            subject=f"Versicherungsschein {POLICY_GEBAEUDE}",
            pages=[
                [
                    f"Versicherungsort: {STREET}, {CITY} · Einfamilienhaus, Baujahr 1978",
                    "Versicherte Gefahren: Feuer, Leitungswasser, Sturm/Hagel, Elementar",
                    ("t", [
                        ("Versicherungsbeginn", "01.07.2022"),
                        ("Versicherungssumme (Wert 1914)", "21.400 Mark"),
                        ("Selbstbeteiligung", eur(500)),
                        ("Jahresbeitrag", eur(1046.30)),
                    ]),
                ],
                [
                    ("h", "Besondere Vereinbarungen"),
                    "Ihre Versicherung schließt Elementarschäden (Überschwemmung, Rückstau) ein. Der Beitrag wird jährlich zum 01.07. per Lastschrift eingezogen.",
                    closing(ELBE[0]),
                ],
            ],
            amounts=[("premium", 1046.30), ("deductible", 500.00)], refs=[POLICY_GEBAEUDE],
            frequency="yearly", period="2022", tags=["haus"],
        ),
        Doc(
            file="Elbe_Wohngebaeude_Beitragsrechnung_2025.pdf",
            title="Wohngebäudeversicherung · Beitragsrechnung 2025",
            sender=ELBE, date="2025-06-02", category="insurance",
            subject=f"Beitragsrechnung {POLICY_GEBAEUDE} für 01.07.2025 bis 30.06.2026",
            pages=[[
                "Sehr geehrte Familie Brandt,\nfür Ihre Wohngebäudeversicherung berechnen wir den folgenden Jahresbeitrag. Durch den Anpassungsfaktor steigt der Beitrag um 7,9 Prozent.",
                ("t", [("Jahresbeitrag", eur(1188.40)), ("Fällig am", "01.07.2025")]),
                "Der Betrag wird per SEPA-Lastschrift von Ihrem Konto eingezogen.",
                closing(ELBE[0]),
            ]],
            amounts=[("premium", 1188.40)], refs=[POLICY_GEBAEUDE], frequency="yearly", period="2025", tags=["haus"],
        ),
        Doc(
            file="Elbe_Wohngebaeude_Rueckerstattung_2025.pdf",
            title="Wohngebäudeversicherung · Beitragsrückerstattung",
            sender=ELBE, date="2025-11-20", category="insurance",
            subject="Rückerstattung aus Ihrer Wohngebäudeversicherung für 2025",
            pages=[[
                "Sehr geehrte Familie Brandt,\nwegen des schadenfreien Verlaufs erstatten wir Ihnen einen Teil des Beitrags.",
                ("t", [("Rückerstattung", eur(87.40)), ("Überweisung auf", IBAN)]),
                "Ihre Versicherung bleibt unverändert bestehen.",
                closing(ELBE[0]),
            ]],
            amounts=[("refund", 87.40)], refs=[POLICY_GEBAEUDE], period="2025", tags=["haus"],
        ),
        Doc(
            file="Elbe_Risikoleben_Jahresmitteilung_2024.pdf",
            title="Risikolebensversicherung · Jahresmitteilung 2024",
            sender=ELBE, date="2025-01-29", category="insurance",
            subject="Ihre Risikolebensversicherung RL-55-903114",
            to=(JONAS, STREET, CITY),
            pages=[[
                "Versicherte Person: Jonas Brandt · Bezugsberechtigt: Miriam Brandt",
                ("t", [("Versicherungssumme", eur(250000)), ("Jahresbeitrag 2024", eur(214.80))]),
                "Die Versicherung dient der Absicherung der Baufinanzierung.",
                closing(ELBE[0]),
            ]],
            amounts=[("premium", 214.80)], refs=["RL-55-903114"], frequency="yearly", period="2024",
        ),
        Doc(
            file="Nordlicht_Hausrat_Nachtrag_2025.pdf",
            title="Hausratversicherung · Nachtrag zum Versicherungsschein",
            sender=NORDLICHT, date="2025-03-18", category="insurance",
            subject=f"Nachtrag zum Versicherungsschein {POLICY_HAUSRAT}",
            pages=[
                [
                    "Sehr geehrte Familie Brandt,\nwie gewünscht haben wir Ihre Hausratversicherung angepasst.",
                    "Neue Versicherungssumme 65.000 EUR ab 01.04.2025. Der Unterversicherungsverzicht gilt weiter.",
                    ("t", [
                        ("Versicherungssumme", eur(65000)),
                        ("Selbstbeteiligung", eur(150)),
                        ("Neuer Jahresbeitrag", eur(176.90)),
                    ]),
                ],
                [
                    ("h", "Ihre Versicherung im Überblick"),
                    "Eingeschlossen: Fahrraddiebstahl bis 2.000 EUR, Überspannung, grobe Fahrlässigkeit.",
                    closing(NORDLICHT[0]),
                ],
            ],
            amounts=[("deductible", 150.00), ("premium", 176.90)], refs=[POLICY_HAUSRAT],
            period="2025", tags=["haus"],
        ),
        Doc(
            file="Nordlicht_Hausrat_Beitragsrechnung_2024.pdf",
            title="Hausratversicherung · Beitragsrechnung 2024",
            sender=NORDLICHT, date="2024-03-11", category="insurance",
            subject=f"Beitragsrechnung {POLICY_HAUSRAT}",
            pages=[[
                "Ihre Hausratversicherung für den Zeitraum 01.04.2024 bis 31.03.2025.",
                ("t", [("Versicherungssumme", eur(52000)), ("Jahresbeitrag", eur(148.20))]),
                closing(NORDLICHT[0]),
            ]],
            amounts=[("premium", 148.20)], refs=[POLICY_HAUSRAT], frequency="yearly", period="2024",
        ),
        Doc(
            file="Nordlicht_Haftpflicht_Versicherungsschein_2021.pdf",
            title="Privathaftpflichtversicherung · Versicherungsschein",
            sender=NORDLICHT, date="2021-02-08", category="insurance",
            subject=f"Versicherungsschein {POLICY_HAFTPFLICHT}",
            to=(NAMES, OLD_STREET, OLD_CITY),
            pages=[[
                "Tarif Familie Komfort · Deckungssumme 10 Mio. EUR pauschal für Personen- und Sachschäden",
                ("t", [("Versicherungsbeginn", "01.03.2021"), ("Jahresbeitrag", eur(79.50)), ("Selbstbeteiligung", eur(0))]),
                closing(NORDLICHT[0]),
            ]],
            amounts=[("premium", 79.50)], refs=[POLICY_HAFTPFLICHT], frequency="yearly", period="2021",
        ),
        Doc(
            file="Nordlicht_Haftpflicht_Beitragsrechnung_2026.pdf",
            title="Privathaftpflichtversicherung · Beitragsrechnung 2026",
            sender=NORDLICHT, date="2026-02-09", category="insurance",
            subject=f"Beitragsrechnung {POLICY_HAFTPFLICHT}",
            pages=[[
                "Ihre Privathaftpflichtversicherung für den Zeitraum 01.03.2026 bis 28.02.2027.",
                ("t", [("Jahresbeitrag", eur(86.70)), ("Fällig am", "01.03.2026")]),
                closing(NORDLICHT[0]),
            ]],
            amounts=[("premium", 86.70)], refs=[POLICY_HAFTPFLICHT], frequency="yearly", period="2026",
        ),
    ]


def vehicle() -> list[Doc]:
    docs = []
    for year, premium, issued, sf in ((2023, 588.40, "2023-02-10", "SF 6"), (2024, 611.20, "2024-02-09", "SF 7"), (2025, 642.80, "2025-02-12", "SF 8"), (2026, 668.90, "2026-02-11", "SF 9")):
        docs.append(
            Doc(
                file=f"Rheinland_Kfz_Beitragsrechnung_{year}.pdf",
                title=f"Kfz-Versicherung · Beitragsrechnung {year}",
                sender=RHEINLAND, date=issued, category="vehicle",
                subject=f"Kfz-Haftpflicht- und Vollkaskoversicherung {year} · {POLICY_KFZ}",
                pages=[
                    [
                        "Fahrzeug: Kombi, Erstzulassung 03/2019 · Kennzeichen NS-JB 214",
                        ("t", [
                            (f"Kfz-Haftpflicht ({sf})", eur(premium * 0.58)),
                            ("Vollkasko (SB 300 EUR)", eur(premium * 0.42)),
                            ("Jahresbeitrag", eur(premium)),
                            ("Fällig am", f"01.03.{year}"),
                        ]),
                        "Der Beitrag wird per Lastschrift eingezogen.",
                    ],
                    [
                        ("h", "Schadenfreiheitsklasse"),
                        f"Ihr Vertrag ist schadenfrei verlaufen. Ihre Kfz-Versicherung wird in die Klasse {sf} eingestuft.",
                        closing(RHEINLAND[0]),
                    ],
                ],
                amounts=[("premium", premium)], refs=[POLICY_KFZ], frequency="yearly", period=str(year), tags=["auto"],
            )
        )
    docs += [
        Doc(
            file="Kfz-Steuerbescheid_2022.pdf",
            title="Kfz-Steuerbescheid",
            sender=HAUPTZOLLAMT, date="2022-04-05", category="vehicle",
            subject="Festsetzung der Kraftfahrzeugsteuer für NS-JB 214",
            pages=[[
                "Die Kraftfahrzeugsteuer wird ab 01.04.2022 auf unbestimmte Zeit festgesetzt.",
                ("t", [("Hubraum", "1.598 ccm"), ("CO2-Emission", "118 g/km"), ("Jahressteuer", eur(132.00))]),
                "Die Steuer wird jährlich im Voraus per Lastschrift eingezogen. Gegen diesen Steuerbescheid ist der Einspruch zulässig.",
                closing(HAUPTZOLLAMT[0]),
            ]],
            amounts=[("vehicle_tax", 132.00)], refs=["NS-JB 214"], frequency="yearly", period="2022", tags=["auto"],
        ),
        Doc(
            file="Autohaus_Weber_Inspektion_2024.pdf",
            title="Werkstattrechnung · Inspektion",
            sender=AUTOHAUS, date="2024-05-16", category="vehicle",
            subject="Rechnung R-24-03318 · Inspektion mit Ölwechsel",
            to=(JONAS, STREET, CITY),
            pages=[[
                "Fahrzeug NS-JB 214 · Kilometerstand 68.412",
                ("t", [
                    ("Inspektion nach Herstellervorgabe", eur(189.00)),
                    ("Motoröl 5W-30, 4,5 l", eur(67.50)),
                    ("Bremsflüssigkeit wechseln", eur(54.90)),
                    ("Nettobetrag", eur(311.40)),
                    ("Umsatzsteuer 19 %", eur(59.17)),
                    ("Rechnungsbetrag", eur(370.57)),
                ]),
            ]],
            amounts=[("invoice_total", 370.57), ("vat", 59.17)], refs=["R-24-03318"], period="2024-05", tags=["auto"],
        ),
        Doc(
            file="Pruefstelle_Hauptuntersuchung_2025.pdf",
            title="Prüfbericht Hauptuntersuchung",
            sender=PRUEFSTELLE, date="2025-03-27", category="vehicle",
            subject="Untersuchungsbericht nach § 29 StVZO · NS-JB 214",
            pages=[[
                "Ergebnis: ohne festgestellte Mängel. Prüfplakette erteilt bis 03/2027.",
                ("t", [("Hauptuntersuchung", eur(139.00)), ("Nächste HU", "03/2027")]),
            ]],
            amounts=[("invoice_total", 139.00)], refs=["NS-JB 214"], period="2025", tags=["auto"],
        ),
    ]
    return docs


def bank() -> list[Doc]:
    docs = []
    statements = [
        ("2024-11", "November 2024", "2024-12-02", 3184.22, 2856.04, []),
        ("2025-02", "Februar 2025", "2025-03-03", 2611.95, 2204.17, [("Lastschrift Rheinland Versicherung KH-2291-7741 Kfz", 642.80)]),
        ("2025-07", "Juli 2025", "2025-08-01", 2944.10, 1907.38, [("Lastschrift Elbe Versicherung AG WG-7730-0415", 1188.40)]),
        ("2026-10", "Oktober 2026", "2026-11-02", 3402.66, 3651.09, []),
    ]
    for period, label, issued, opening, closing_bal, extra in statements:
        rows = [
            ("Gehalt Brückner Logistik GmbH", "+" + eur(2884.13)),
            ("Gehalt Stadtbibliothek Nordstadt", "+" + eur(2216.40)),
            ("Darlehensrate Stadtsparkasse 7004418", "-" + eur(1420.00)),
            ("Lastschrift Stadtwerke Nordstadt Abschlag", "-" + eur(146.00)),
            ("Lastschrift Funkwelle Kommunikation", "-" + eur(39.99)),
        ] + [(t, "-" + eur(v)) for t, v in extra]
        pages = [
            [
                f"Kontoauszug {label} · Girokonto {IBAN}",
                ("t", [("Kontostand am Monatsanfang", eur(opening))] + rows[:4]),
            ],
            [
                ("h", "Umsätze (Fortsetzung)"),
                ("t", rows[4:] + [("Kartenzahlungen, gesamt", "-" + eur(812.33))]),
            ],
            [
                ("t", [("Kontostand am Monatsende", eur(closing_bal))]),
                "Bitte prüfen Sie die Umsätze. Einwendungen sind innerhalb von sechs Wochen zu erheben.",
            ],
        ]
        amounts = [("direct_debit", extra[0][1])] if extra else []
        docs.append(
            Doc(
                file=f"Kontoauszug_{period}.pdf",
                title=f"Kontoauszug {label}",
                sender=SPARKASSE, date=issued, category="financial",
                subject=f"Kontoauszug {label}",
                pages=pages,
                amounts=amounts + [("closing_balance", closing_bal)],
                refs=[IBAN], frequency="monthly", period=period,
            )
        )
    for year, rest, interest in ((2023, 228410.55, 6390.12), (2024, 217620.30, 6031.88)):
        docs.append(
            Doc(
                file=f"Baufinanzierung_Jahreskontoauszug_{year}.pdf",
                title=f"Baufinanzierung · Jahreskontoauszug {year}",
                sender=SPARKASSE, date=f"{year + 1}-01-08", category="financial",
                subject=f"Darlehen 7004418 · Jahreskontoauszug {year}",
                pages=[[
                    "Annuitätendarlehen, Sollzins 2,79 % fest bis 30.06.2037",
                    ("t", [
                        ("Gezahlte Raten", eur(17040.00)),
                        ("davon Zinsen", eur(interest)),
                        ("Restschuld am 31.12.", eur(rest)),
                    ]),
                    closing(SPARKASSE[0]),
                ]],
                amounts=[("interest", interest), ("closing_balance", rest)],
                refs=["Darlehen 7004418"], frequency="yearly", period=str(year), tags=["haus"],
            )
        )
    docs.append(
        Doc(
            file="Jahressteuerbescheinigung_2024.pdf",
            title="Jahressteuerbescheinigung 2024",
            sender=SPARKASSE, date="2025-02-14", category="financial",
            subject="Steuerbescheinigung für Kapitalerträge 2024",
            pages=[[
                "Für das Tagesgeldkonto und das Depot. Der Sparer-Pauschbetrag wurde laut Freistellungsauftrag berücksichtigt.",
                ("t", [
                    ("Kapitalerträge", eur(684.12)),
                    ("Genutzter Sparer-Pauschbetrag", eur(684.12)),
                    ("Kapitalertragsteuer", eur(0)),
                ]),
                "Diese Bescheinigung dient der Vorlage beim Finanzamt.",
            ]],
            amounts=[("capital_income", 684.12)], frequency="yearly", period="2024", tags=["steuer-2024"],
        )
    )
    return docs


def home() -> list[Doc]:
    docs = []
    for year, kwh, cost, balance in ((2023, 3412, 1398.40, -96.40), (2024, 3288, 1342.75, 63.25), (2025, 3190, 1311.20, 104.80)):
        kind = "refund" if balance > 0 else "back_payment"
        docs.append(
            Doc(
                file=f"Stadtwerke_Jahresabrechnung_Strom_{year}.pdf",
                title=f"Jahresabrechnung Strom {year}",
                sender=STADTWERKE, date=f"{year + 1}-01-20", category="utility",
                subject=f"Ihre Stromabrechnung für 01.01.{year} bis 31.12.{year}",
                pages=[
                    [
                        "Kundennummer 300 418 227 · Zähler 1ESY1160 553 812",
                        ("t", [
                            ("Verbrauch", f"{kwh:,} kWh".replace(",", ".")),
                            ("Kosten gesamt (brutto)", eur(cost)),
                            ("Geleistete Abschläge", eur(cost + balance)),
                            ("Guthaben" if balance > 0 else "Nachzahlung", eur(abs(balance))),
                        ]),
                    ],
                    [
                        ("h", "Ihr neuer Abschlag"),
                        f"Ab Februar {year + 1} beträgt Ihr monatlicher Abschlag {eur(round(cost / 12, 0))}.",
                        closing(STADTWERKE[0]),
                    ],
                ],
                amounts=[(kind, abs(balance)), ("annual_cost", cost)],
                refs=["Kundennummer 300 418 227"], frequency="yearly", period=str(year), tags=["haus"],
            )
        )
    docs += [
        Doc(
            file="Stadtwerke_Gas_2024.pdf",
            title="Jahresabrechnung Erdgas 2024",
            sender=STADTWERKE, date="2025-01-20", category="utility",
            subject="Ihre Gasabrechnung für 01.01.2024 bis 31.12.2024",
            pages=[[
                "Kundennummer 300 418 227 · Gaszähler 7GMT0040 118 004",
                ("t", [("Verbrauch", "14.860 kWh"), ("Kosten gesamt (brutto)", eur(1708.90)), ("Nachzahlung", eur(212.90))]),
                closing(STADTWERKE[0]),
            ]],
            amounts=[("back_payment", 212.90), ("annual_cost", 1708.90)], frequency="yearly", period="2024", tags=["haus"],
        ),
        Doc(
            file="Grundsteuerbescheid_2025.pdf",
            title="Grundsteuerbescheid 2025",
            sender=STADT, date="2025-01-30", category="tax",
            subject="Bescheid über Grundsteuer ab dem Kalenderjahr 2025",
            pages=[[
                f"Grundstück {STREET} · Aktenzeichen 112-0418-7",
                "Die Steuer wird nach dem neuen Grundsteuerwert ab 2025 festgesetzt.",
                ("t", [("Grundsteuermessbetrag", eur(84.20)), ("Hebesatz", "495 %"), ("Jahressteuer", eur(416.79)), ("Vierteljährlich fällig", eur(104.20))]),
                closing(STADT[0]),
            ]],
            amounts=[("property_tax", 416.79)], refs=["112-0418-7"], frequency="yearly", period="2025", tags=["haus", "steuer-2025"],
        ),
        Doc(
            file="Funkwelle_Rechnung_2025-09.pdf",
            title="Rechnung Internet und Festnetz September 2025",
            sender=FUNKWELLE, date="2025-09-04", category="utility",
            subject="Ihre Rechnung vom 04.09.2025 · Kundennummer FW-88230174",
            pages=[[
                ("t", [("Glasfaser 250 (Grundgebühr)", eur(39.99)), ("Verbindungen", eur(0)), ("Rechnungsbetrag", eur(39.99))]),
                "Der Betrag wird am 12.09.2025 von Ihrem Konto abgebucht.",
            ]],
            amounts=[("invoice_total", 39.99)], refs=["FW-88230174"], frequency="monthly", period="2025-09",
        ),
        Doc(
            file="Funkwelle_Rechnung_2026-11.pdf",
            title="Rechnung Internet und Festnetz November 2026",
            sender=FUNKWELLE, date="2026-11-04", category="utility",
            subject="Ihre Rechnung vom 04.11.2026 · Kundennummer FW-88230174",
            pages=[[
                ("t", [("Glasfaser 250 (Grundgebühr)", eur(42.99)), ("Verbindungen", eur(1.20)), ("Rechnungsbetrag", eur(44.19))]),
                "Der Betrag wird am 12.11.2026 von Ihrem Konto abgebucht.",
            ]],
            amounts=[("invoice_total", 44.19)], refs=["FW-88230174"], frequency="monthly", period="2026-11",
        ),
        Doc(
            file="Elektro_Fischer_Rechnung_2023.pdf",
            title="Handwerkerrechnung · Elektroinstallation Küche",
            sender=ELEKTRO, date="2023-04-21", category="invoice",
            subject="Rechnung 23-0617",
            pages=[[
                f"Leistungsort: {STREET}, {CITY}",
                ("t", [
                    ("Arbeitslohn 14 Std.", eur(840.00)),
                    ("Material", eur(412.60)),
                    ("Nettobetrag", eur(1252.60)),
                    ("Umsatzsteuer 19 %", eur(237.99)),
                    ("Rechnungsbetrag", eur(1490.59)),
                ]),
                "Im Rechnungsbetrag enthaltene Lohnkosten nach § 35a EStG: 999,60 EUR (brutto). Steuerlich als Handwerkerleistung absetzbar.",
            ]],
            amounts=[("invoice_total", 1490.59), ("labour_cost", 999.60)], refs=["23-0617"], period="2023", tags=["haus", "steuer-2023"],
        ),
    ]
    return docs


def rental() -> list[Doc]:
    return [
        Doc(
            file="Mietvertrag_Kastanienallee_2019.pdf",
            title="Mietvertrag Kastanienallee 7",
            sender=KRAMER, date="2019-05-14", category="legal",
            subject="Mietvertrag über Wohnraum",
            to=(NAMES, OLD_STREET, OLD_CITY),
            pages=[
                [
                    "zwischen Hausverwaltung Kramer & Söhne (Vermieter) und Jonas und Miriam Brandt (Mieter)",
                    f"§ 1 Mietsache: 3-Zimmer-Wohnung, 2. OG links, {OLD_STREET}, {OLD_CITY}, ca. 78 m².",
                    ("t", [("Nettokaltmiete", eur(690.00)), ("Vorauszahlung Betriebskosten", eur(185.00)), ("Monatliche Miete gesamt", eur(875.00)), ("Mietkaution", eur(2070.00))]),
                ],
                [
                    "§ 3 Mietbeginn: 01.07.2019. Das Mietverhältnis läuft auf unbestimmte Zeit.",
                    "§ 5 Kündigung: Es gelten die gesetzlichen Kündigungsfristen.",
                    "Nordstadt, den 14.05.2019 · Unterschrift Vermieter · Unterschrift Mieter",
                ],
            ],
            amounts=[("monthly_rent", 875.00), ("deposit", 2070.00)], refs=["Whg. 2.OG links"], period="2019", tags=["wohnung"],
        ),
        Doc(
            file="Nebenkostenabrechnung_2020.pdf",
            title="Betriebskostenabrechnung 2020",
            sender=KRAMER, date="2021-06-08", category="utility",
            subject="Betriebskostenabrechnung für den Zeitraum 01.01.2020 bis 31.12.2020",
            to=(NAMES, OLD_STREET, OLD_CITY),
            pages=[[
                ("t", [("Heizung und Warmwasser", eur(1104.20)), ("Grundsteuer, Müll, Wasser", eur(866.40)), ("Hausmeister, Treppenreinigung", eur(271.90)), ("Summe", eur(2242.50)), ("Vorauszahlungen", eur(2220.00)), ("Nachzahlung", eur(22.50))]),
                "Bitte überweisen Sie die Nachzahlung bis zum 15.07.2021.",
            ]],
            amounts=[("back_payment", 22.50)], frequency="yearly", period="2020", tags=["wohnung"],
        ),
        Doc(
            file="Nebenkostenabrechnung_2021.pdf",
            title="Betriebskostenabrechnung 2021",
            sender=KRAMER, date="2022-05-30", category="utility",
            subject="Betriebskostenabrechnung für den Zeitraum 01.01.2021 bis 31.12.2021",
            to=(NAMES, OLD_STREET, OLD_CITY),
            pages=[[
                ("t", [("Heizung und Warmwasser", eur(996.80)), ("Grundsteuer, Müll, Wasser", eur(874.10)), ("Hausmeister, Treppenreinigung", eur(279.30)), ("Summe", eur(2150.20)), ("Vorauszahlungen", eur(2220.00)), ("Guthaben", eur(69.80))]),
                "Das Guthaben wird mit der nächsten Miete verrechnet.",
            ]],
            amounts=[("refund", 69.80)], frequency="yearly", period="2021", tags=["wohnung"],
        ),
        Doc(
            file="Kuendigungsbestaetigung_Wohnung_2022.pdf",
            title="Bestätigung der Kündigung · Kastanienallee 7",
            sender=KRAMER, date="2022-03-09", category="legal",
            subject="Ihre Kündigung vom 28.02.2022",
            to=(NAMES, OLD_STREET, OLD_CITY),
            pages=[[
                "Wir bestätigen den Eingang Ihrer Kündigung. Das Mietverhältnis endet zum 31.05.2022.",
                "Die Wohnungsübergabe vereinbaren wir mit Ihnen. Über die Mietkaution rechnen wir nach der letzten Betriebskostenabrechnung ab.",
                closing(KRAMER[0]),
            ]],
            amounts=[("deposit", 2070.00)], period="2022", tags=["wohnung"],
        ),
    ]


def work() -> list[Doc]:
    return [
        Doc(
            file="Arbeitsvertrag_Brueckner_2021.pdf",
            title="Arbeitsvertrag Brückner Logistik",
            sender=BRUECKNER, date="2021-09-15", category="work",
            subject="Arbeitsvertrag",
            to=(JONAS, OLD_STREET, OLD_CITY),
            pages=[
                [
                    "zwischen der Brückner Logistik GmbH und Herrn Jonas Brandt",
                    "§ 1 Beginn und Tätigkeit: Herr Brandt wird ab 01.11.2021 als Disponent im Bereich Lager und Transport eingestellt.",
                    ("t", [("Bruttomonatsgehalt", eur(3150.00)), ("Wochenarbeitszeit", "39 Stunden"), ("Urlaub", "30 Arbeitstage")]),
                ],
                [
                    "§ 6 Probezeit: Die ersten sechs Monate gelten als Probezeit.",
                    "§ 9 Kündigung: Nach der Probezeit gelten die gesetzlichen Fristen.",
                    "Nordstadt-Ost, den 15.09.2021",
                ],
            ],
            amounts=[("gross_pay", 3150.00)], refs=["Personalnummer 20417"], period="2021",
        ),
        Doc(
            file="Gehaltsabrechnung_2024-12.pdf",
            title="Entgeltabrechnung Dezember 2024",
            sender=BRUECKNER, date="2024-12-20", category="work",
            subject="Abrechnung der Brutto/Netto-Bezüge für Dezember 2024",
            to=(JONAS, STREET, CITY),
            pages=[[
                "Personalnummer 20417 · Steuerklasse 4 · Krankenkasse Hanse Krankenkasse",
                ("t", [("Gehalt", eur(3405.00)), ("Weihnachtsgeld", eur(1702.50)), ("Gesamtbrutto", eur(5107.50)), ("Lohnsteuer", eur(812.33)), ("Sozialversicherung", eur(1068.90)), ("Auszahlungsbetrag", eur(3226.27))]),
            ]],
            amounts=[("net_pay", 3226.27), ("gross_pay", 5107.50)], refs=["Personalnummer 20417"], frequency="monthly", period="2024-12",
        ),
        Doc(
            file="Gehaltsabrechnung_2026-06.pdf",
            title="Entgeltabrechnung Juni 2026",
            sender=BRUECKNER, date="2026-06-25", category="work",
            subject="Abrechnung der Brutto/Netto-Bezüge für Juni 2026",
            to=(JONAS, STREET, CITY),
            pages=[[
                "Personalnummer 20417 · Steuerklasse 4 · Krankenkasse Hanse Krankenkasse",
                ("t", [("Gehalt", eur(3560.00)), ("Gesamtbrutto", eur(3560.00)), ("Lohnsteuer", eur(447.08)), ("Sozialversicherung", eur(749.92)), ("Auszahlungsbetrag", eur(2363.00))]),
            ]],
            amounts=[("net_pay", 2363.00), ("gross_pay", 3560.00)], refs=["Personalnummer 20417"], frequency="monthly", period="2026-06",
        ),
        Doc(
            file="Zwischenzeugnis_2024.pdf",
            title="Zwischenzeugnis Jonas Brandt",
            sender=BRUECKNER, date="2024-07-01", category="work",
            subject="Zwischenzeugnis",
            to=(JONAS, STREET, CITY),
            pages=[[
                "Herr Jonas Brandt, geboren am 12.03.1988, ist seit dem 01.11.2021 als Disponent in unserem Unternehmen tätig.",
                "Herr Brandt erledigte die ihm übertragenen Aufgaben stets zu unserer vollsten Zufriedenheit. Sein Verhalten gegenüber Vorgesetzten, Kollegen und Kunden war stets einwandfrei.",
                "Dieses Zwischenzeugnis wird auf Wunsch von Herrn Brandt wegen eines Wechsels der Vorgesetzten erstellt.",
                "Nordstadt-Ost, den 01.07.2024 · Personalleitung",
            ]],
            refs=["Personalnummer 20417"], period="2024",
        ),
    ]


def archive() -> list[Doc]:
    return tax_assessments() + lohnsteuer() + health() + insurance() + vehicle() + bank() + home() + rental() + work()


# ── PDF rendering ────────────────────────────────────────────────────────────
_LATIN1 = str.maketrans({"–": "-", "—": "-", "„": '"', "“": '"', "”": '"', "’": "'", "€": "EUR"})


def l1(text: str) -> str:
    """The core PDF fonts are Latin-1: keep umlauts, replace the rest."""
    return text.translate(_LATIN1).encode("latin-1", "replace").decode("latin-1")


class Letter(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("helvetica", "I", 7)
        self.set_text_color(140, 140, 140)
        self.cell(0, 8, l1(f"Musterdokument · fiktive Daten · MyMemex Demo · Seite {self.page_no()} von {{nb}}"), align="C")
        self.set_text_color(0, 0, 0)


def render(doc: Doc, path: Path) -> None:
    pdf = Letter(format="A4")
    pdf.set_title(l1(doc.title))
    pdf.set_author(l1(doc.sender[0]))
    pdf.set_creation_date(datetime.fromisoformat(doc.date))
    pdf.set_auto_page_break(True, margin=20)
    pdf.set_margins(22, 18, 20)
    width = 210 - 22 - 20

    for i, blocks in enumerate(doc.pages):
        pdf.add_page()
        if i == 0:
            pdf.set_font("helvetica", "B", 15)
            pdf.cell(0, 8, l1(doc.sender[0]), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("helvetica", "", 8)
            pdf.cell(0, 4, l1(doc.sender[1]), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(10)
            pdf.set_font("helvetica", "", 10)
            top = pdf.get_y()
            for line in doc.to:
                pdf.cell(90, 5, l1(line), new_x="LMARGIN", new_y="NEXT")
            pdf.set_xy(130, top)
            pdf.multi_cell(58, 5, l1(f"Datum: {dmy(doc.date)}"), align="R")
            pdf.set_y(top + 24)
            pdf.set_font("helvetica", "B", 11)
            pdf.multi_cell(width, 6, l1(doc.subject))
            pdf.ln(3)
        else:
            pdf.set_font("helvetica", "", 8)
            pdf.cell(0, 5, l1(f"{doc.sender[0]} · {doc.title} · {dmy(doc.date)}"), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(4)

        for block in blocks:
            if isinstance(block, str):
                pdf.set_font("helvetica", "", 10)
                pdf.multi_cell(width, 5, l1(block))
                pdf.ln(3)
            elif block[0] == "h":
                pdf.set_font("helvetica", "B", 10)
                pdf.multi_cell(width, 6, l1(block[1]))
                pdf.ln(1)
            elif block[0] == "t":
                pdf.set_font("helvetica", "", 10)
                for label, value in block[1]:
                    pdf.cell(width - 45, 6.5, l1(label), border="B")
                    pdf.cell(45, 6.5, l1(value), border="B", align="R", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(4)

    pdf.output(str(path))
    ts = datetime.fromisoformat(doc.date).timestamp()
    os.utime(path, (ts, ts))


# ── Ingest ───────────────────────────────────────────────────────────────────
class GroundTruth(LLMClient):
    """Stands in for the extraction model: answers with what the seed wrote."""

    def __init__(self, answer: dict[str, Any]):
        self.answer = answer

    async def generate(self, prompt: str, system: str | None = None, json_mode: bool = False) -> str:
        raise NotImplementedError

    async def generate_json(self, prompt: str, system: str | None = None) -> dict[str, Any]:
        return self.answer


async def wipe() -> None:
    from sqlalchemy import text

    async with get_session() as session:
        for table in ("document_tags", "tags", "chunks", "file_paths", "document_fields", "documents", "tasks"):
            await session.execute(text(f"DELETE FROM {table}"))
        await session.commit()


async def seed_demo() -> None:
    config = load_config()
    print(f"🌱 Seeding demo into {config.database.path}")
    await init_database(config.database.path)

    print("🧹 Wiping existing records and sample files")
    await wipe()
    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)
    DOCS_DIR.mkdir(parents=True)

    docs = archive()
    names = [d.file for d in docs]
    assert len(names) == len(set(names)), "duplicate file names"
    for d in docs:
        render(d, DOCS_DIR / d.file)
    print(f"📄 Wrote {len(docs)} PDFs to {DOCS_DIR}")

    for d in docs:
        await handle_new_file(DOCS_DIR / d.file, config)
    await task_worker(config, exit_when_empty=True)

    by_file = {d.file: d for d in docs}
    service_config = config.model_copy(deep=True)
    service_config.extraction.enabled = True
    missing = []
    async with get_session() as session:
        rows, _ = await DocumentRepository(session).list_documents(per_page=10000)
        ids = {r.original_filename: r.id for r in rows}
    for name, d in by_file.items():
        doc_id = ids.get(name)
        if doc_id is None:
            missing.append(name)
            continue
        result = await ExtractionService(service_config, llm_client=GroundTruth(d.truth())).extract_document(doc_id)
        if result is None:
            missing.append(name)
            continue
        async with get_session() as session:
            repo = DocumentRepository(session)
            doc = await repo.get_by_id(doc_id)
            await repo.update(doc, summary=d.summary, status="processed", processed_at=datetime.now(timezone.utc).replace(tzinfo=None))
            tags = TagRepository(session)
            for tag in d.tags:
                await tags.add_to_document(doc_id, tag, is_auto=True)
    # Extraction queues a routing task per document; with no rules it is a no-op.
    await task_worker(config, exit_when_empty=True)

    if missing:
        raise SystemExit(f"❌ Not ingested or not extracted: {', '.join(missing)}")
    print(f"✅ Seeded {len(docs)} documents with categories and amounts.")


if __name__ == "__main__":
    asyncio.run(seed_demo())

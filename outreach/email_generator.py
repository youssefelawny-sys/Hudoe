"""Fern outreach email generator.

Builds short, plain-text, English cold emails (the "Trojan Horse" free-teardown
angle) from rows in leads.csv. No HTML, no tracking, no hype words.

observed_sfda_hook format:  "<type>"  or  "<type>: <specific detail>"
  type = claims   -> SFDA.CO/GSO 2528:2024 claim wording (detail = exact phrase seen, e.g. calms acne-prone skin)
  type = ampoule  -> Jan 1 2027 syringe-packaging ban + Arabic/English ampoule/vial warnings
  type = ghad     -> multi-SKU GHAD renewals / FASEH shipment readiness
"""

from __future__ import annotations

import re

BODY_MIN_WORDS = 90
BODY_MAX_WORDS = 120
NAME_PLACEHOLDER = "[My Name]"
SIGNATURE = "Best,\n{name}\nFern — SFDA Cosmetics Compliance"

BANNED_WORDS = [
    "revolutionary", "game-changing", "game changer", "cutting-edge", "disruptive",
    "synergy", "best-in-class", "world-class", "unlock", "supercharge",
    "guaranteed", "act now", "limited time", "free!!!", "!!!",
]

OFFER = (
    "I'm building Fern, a pre-shipment compliance tool for Saudi cosmetics importers, "
    "and I'm validating it with free checks. I can send you a 1-page "
    "Fern Pre-GHAD Risk Teardown on 3–5 of your live SKUs: {focus}. No pitch attached."
)


def _first_name(contact_name: str) -> str:
    contact_name = (contact_name or "").strip()
    return contact_name.split()[0] if contact_name else ""


def _parse_hook(raw: str) -> tuple[str, str]:
    raw = (raw or "").strip()
    if ":" in raw:
        kind, detail = raw.split(":", 1)
    else:
        kind, detail = raw, ""
    kind = kind.strip().lower()
    if kind not in {"claims", "ampoule", "ghad"}:
        raise ValueError(f"observed_sfda_hook must start with claims|ampoule|ghad, got {raw!r}")
    return kind, detail.strip().strip('"').strip("'")


def _intro(segment: str, company: str, brand: str) -> str:
    if segment == "secondary_brand" or brand.lower().startswith(company.lower()):
        return f"I came across the {brand} range in Saudi Arabia."
    if segment == "channel_partner":
        return f"I know {company} handles SFDA work for cosmetics brands, including {brand}."
    return f"I noticed {company} carries {brand} in Saudi Arabia."


def _claims(company: str, brand: str, detail: str, segment: str = "") -> tuple[str, str]:
    if detail:
        seen = (
            f'A phrase I saw on the {brand} listing, "{detail}", reads close to the '
            "medical-claim wording that SFDA.CO/GSO 2528:2024 can treat as outside the cosmetic category."
        )
    else:
        seen = (
            "Skincare copy often drifts into medical-claim wording, such as \"treats\", "
            "\"heals\" or \"anti-inflammatory\", which SFDA.CO/GSO 2528:2024 can treat as "
            "outside the cosmetic category."
        )
    p1 = (
        f"{_intro(segment, company, brand)} {seen} Phrases like that "
        "often lead to held shipments and re-stickering."
    )
    focus = "claim wording, label text and restricted ingredients under SFDA.CO/GSO 1943:2024"
    cta = "Would that be useful before your next shipment?"
    subject = f"{brand} claim wording before your next KSA shipment"
    return subject, "\n\n".join([p1, OFFER.format(focus=focus), cta])


def _ampoule(company: str, brand: str, detail: str, segment: str = "") -> tuple[str, str]:
    if detail:
        lead_in = f"{company}'s {brand} range includes the {detail}, which stood out given the SFDA rules "
    else:
        lead_in = f"{brand} is known for ampoule formats, which matter more with the SFDA rules "
    p1 = (
        lead_in +
        "starting January 1, 2027: syringe-style cosmetic packaging is banned, and ampoules "
        "and vials need Arabic and English warnings such as \"for external use only\" and "
        "\"do not inject\" on inner and outer packs. Stock in transit is where this bites."
    )
    focus = "packaging, warning labels and claim wording"
    cta = "Want me to send it over before the deadline?"
    subject = f"{brand} ampoules and the January 2027 SFDA rules"
    return subject, "\n\n".join([p1, OFFER.format(focus=focus), cta])


def _ghad(company: str, brand: str, detail: str, segment: str = "") -> tuple[str, str]:
    scope = f" ({detail})" if detail else ""
    if segment == "channel_partner":
        p1 = (
            f"Firms like {company} keep GHAD notifications, label versions and certificates "
            f"aligned across many client SKUs{scope}, usually in spreadsheets and WhatsApp "
            "threads. One outdated label or a missed renewal is often enough to hold a FASEH "
            "shipment, and the client blames whoever touched it last."
        )
        offer = OFFER.replace("3–5 of your live SKUs", "3–5 live SKUs from one of your clients")
        focus = "GHAD and label gaps, risky claims and missing certificates"
        cta = "Would that be useful to test on one client?"
        return "GHAD renewals across client portfolios", "\n\n".join([p1, offer.format(focus=focus), cta])
    p1 = (
        f"With {brand} and the rest of {company}'s portfolio in Saudi Arabia{scope}, keeping "
        "GHAD notifications, label versions and certificates aligned across every SKU is "
        "heavy spreadsheet work. One outdated label or a missed renewal is often enough to "
        "hold a FASEH shipment."
    )
    focus = "GHAD and label gaps, risky claims and missing certificates"
    cta = "Would that help ahead of your next renewal cycle?"
    subject = f"GHAD renewals across your {brand} SKUs"
    return subject, "\n\n".join([p1, OFFER.format(focus=focus), cta])


BUILDERS = {"claims": _claims, "ampoule": _ampoule, "ghad": _ghad}


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][\w'’:.-]*", text))


def lint(body: str) -> list[str]:
    """Return a list of problems; empty list means the email passes guardrails."""
    problems = []
    n = word_count(body)
    if not BODY_MIN_WORDS <= n <= BODY_MAX_WORDS:
        problems.append(f"body is {n} words (allowed {BODY_MIN_WORDS}-{BODY_MAX_WORDS})")
    low = body.lower()
    for w in BANNED_WORDS:
        if w in low:
            problems.append(f"banned word/phrase: {w!r}")
    if "<" in body and ">" in body:
        problems.append("looks like HTML")
    return problems


def generate(lead: dict, sender_name: str | None = None) -> dict:
    """Return {'subject', 'body', 'text', 'words', 'problems'} for one lead row."""
    company = lead["company_name"].strip()
    brand = (lead.get("sample_brand_or_sku") or "").strip() or company
    kind, detail = _parse_hook(lead.get("observed_sfda_hook", ""))
    segment = (lead.get("segment") or "").strip().lower()
    subject, core = BUILDERS[kind](company, brand, detail, segment)

    first = _first_name(lead.get("contact_name", ""))
    greeting = f"Hi {first}," if first else f"Hi {company} team,"
    body = f"{greeting}\n\n{core}"
    text = f"{body}\n\n{SIGNATURE.format(name=sender_name or NAME_PLACEHOLDER)}\n"
    return {
        "subject": subject,
        "body": body,
        "text": text,
        "words": word_count(body),
        "problems": lint(body),
    }


if __name__ == "__main__":
    import csv
    import sys
    from pathlib import Path

    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("leads.csv")
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            e = generate(row)
            print(f"--- {row['id']} {row['company_name']} ({e['words']} words) {e['problems'] or 'OK'}")
            print(f"Subject: {e['subject']}\n\n{e['text']}")

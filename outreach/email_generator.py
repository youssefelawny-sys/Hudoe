"""Fern outreach email generator.

Builds short, plain-text, English cold emails (free label-check offer) from rows
in leads.csv. No HTML, no tracking, no hype words. Written to be read in ten
seconds on a phone and answered with one word.

observed_sfda_hook format:  "<type>"  or  "<type>: <specific detail>"
  type = claims   -> GSO 2528:2024 claim wording (detail = exact phrase seen on their product)
  type = ampoule  -> Jan 1 2027 syringe-pack ban + Arabic/English ampoule/vial warnings
  type = ghad     -> keeping GHAD listings and labels current across many SKUs
"""

from __future__ import annotations

import re

BODY_MIN_WORDS = 50
BODY_MAX_WORDS = 110
NAME_PLACEHOLDER = "[My Name]"
SIGNATURE = "Best,\n{name}\nFern — SFDA Cosmetics Compliance"

BANNED_WORDS = [
    "revolutionary", "game-changing", "game changer", "cutting-edge", "disruptive",
    "synergy", "best-in-class", "world-class", "unlock", "supercharge",
    "guaranteed", "act now", "limited time", "free!!!", "!!!",
]

OFFER = (
    "I used to work at ZATCA on FASAH, and I'm now building Fern, a tool that checks "
    "cosmetics labels before they ship. To test it, I'm doing free 1-page checks on "
    "3–5 SKUs. No sales pitch."
)


def _first_name(contact_name: str) -> str:
    contact_name = (contact_name or "").strip()
    return contact_name.split()[0] if contact_name else ""


def _parse_hook(raw: str) -> tuple[str, str]:
    raw = (raw or "").strip()
    kind, _, detail = raw.partition(":")
    kind = kind.strip().lower()
    if kind not in {"claims", "ampoule", "ghad"}:
        raise ValueError(f"observed_sfda_hook must start with claims|ampoule|ghad, got {raw!r}")
    return kind, detail.strip().strip('"').strip("'")


def _opener(segment: str, company: str, brand: str) -> str:
    if segment == "secondary_brand" or brand.lower().startswith(company.lower()):
        return f"I came across {brand} and like what you're building."
    return f"I saw that {company} carries {brand} in Saudi Arabia."


def _ask(brand: str) -> str:
    return f'Want me to do one for {brand}? Just reply "yes" and I\'ll ask which SKUs.'


def _claims(company: str, brand: str, detail: str, segment: str) -> tuple[str, str]:
    if detail:
        risk = (
            f'One line on your site, "{detail}", is the kind of wording SFDA\'s claims rule '
            "(GSO 2528:2024) treats as medical, not cosmetic."
        )
    else:
        risk = (
            "SFDA's claims rule (GSO 2528:2024) is strict about words like "
            '"treats", "heals" or "anti-inflammatory" on labels and listings.'
        )
    hit = "One such word can mean re-labelling." if segment == "secondary_brand" else "One such word can get a shipment held."
    body = [f"{_opener(segment, company, brand)}", f"{risk} {hit}", OFFER, _ask(brand)]
    return f"Quick question about {brand} labels", "\n\n".join(body)


def _ampoule(company: str, brand: str, detail: str, segment: str) -> tuple[str, str]:
    seen = f" I noticed the {detail} in your range." if detail else ""
    risk = (
        "From January 1, 2027, SFDA bans syringe-style cosmetic packs. Ampoules and vials "
        'will need Arabic and English warnings like "do not inject" on the inner and outer pack.'
    )
    body = [f"{_opener(segment, company, brand)}{seen}", risk, OFFER, _ask(brand)]
    return f"{brand} and the January 2027 SFDA packaging rule", "\n\n".join(body)


def _ghad(company: str, brand: str, detail: str, segment: str) -> tuple[str, str]:
    if segment == "channel_partner":
        body = [
            f"I saw that {company} handles SFDA registration for cosmetics clients.",
            "I used to work at ZATCA on FASAH, and I'm now building Fern, a tool that checks "
            "cosmetics labels, claims and GHAD details "
            "before a shipment, so problems show up before SFDA finds them.",
            "To test it, I'd like to run a free 1-page check on 3–5 SKUs from one of your "
            "clients. No sales pitch, and the result is yours to share with them.",
            'Open to trying it on one client? Just reply "yes".',
        ]
        return "Free label check for one of your cosmetics clients", "\n\n".join(body)
    scope = f" ({detail})" if detail else ""
    risk = (
        f"Keeping GHAD listings, labels and certificates up to date across many SKUs{scope} "
        "is hard to do in spreadsheets. One old label can hold a shipment at FASAH."
    )
    body = [_opener(segment, company, brand), risk, OFFER, _ask(brand)]
    return f"Quick question about {brand} in Saudi Arabia", "\n\n".join(body)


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
    segment = (lead.get("segment") or "").strip().lower()
    kind, detail = _parse_hook(lead.get("observed_sfda_hook", ""))
    subject, core = BUILDERS[kind](company, brand, detail, segment)

    first = _first_name(lead.get("contact_name", ""))
    greeting = f"Hi {first}," if first else "Hi there,"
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

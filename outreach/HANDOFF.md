# Fern outreach — handoff (state as of 17 Dec 2026)

Read this first, then `leads.csv`, `email_generator.py`, `mailer.py`, `followup_templates.md`, `README.md`.

## What this is

Cold outreach for **Fern**, a pre-GHAD / pre-shipment SFDA cosmetics label-compliance tool for Saudi Arabia.
Sender: Youssef (ex-ZATCA, worked on FASAH — this is the credibility line in every email).

- **ICP:** mid-sized Saudi beauty/skincare distributors (30–500 SKUs), growing Saudi indie skincare/derma/fragrance brands, boutique SFDA registration consultancies and customs clearers. Not global conglomerates, not single-product dropshippers.
- **Offer:** a free 1-page "Fern Pre-GHAD Risk Teardown" on 3–5 live SKUs. No sales pitch.
- **Email style:** English, plain text, short (50–110 words), simple words, one ask ("reply yes"), no hype words. Sign-off: `Best, / Youssef / Fern — SFDA Cosmetics Compliance`.

## Rules (do not relax)

1. Max **15 emails per day**, **60–120 s random gap** between sends. Dry run first, then send.
2. Only email addresses **published on the company's own site**. Never guess or build an address.
3. Skip `sent`, `replied`, `bounced`, `do_not_contact`, `research`, `sample`.
4. After each send, write `status=sent` and `sent_at` back to `leads.csv`.
5. Secrets: Gmail **app password** goes only in `outreach/.env` (gitignored). Never put a password in chat, in a file that is committed, or in a commit.
6. `outreach/teardowns/` is client material: gitignored, **never push it**.
7. Git: work on branch `claude/fern-sfda-outreach-system-9u3adq`. No pull request unless Youssef asks.
8. Sending email is outward-facing: show Youssef what will go out before a new batch unless he has already approved it.

## Regulatory facts used in the copy

Checked through search results, not the primary SFDA/GSO texts — verify before making stronger claims.

- **GSO 2528:2024** — cosmetic claims regulation, adopted by SFDA. Write it as "GSO 2528:2024" (Gmail turns "SFDA.CO/GSO" into a link to an unrelated domain). Give no enforcement date.
- **GSO 1943:2024** — cosmetic safety requirements.
- **From 1 Jan 2027:** syringe-style cosmetic packs are banned. Ampoules and vials are *not* banned; they need Arabic + English warnings ("for external use only", "do not inject") on inner and outer packs.
- GHAD listing renewal is **not annual** (renew at least 90 days before expiry). Do not say "annual".
- FASAH is the shipment clearance platform.

## Lead status (`leads.csv`, 56 rows)

| Status | Count | Who |
|---|---|---|
| sent | 24 | 15 Dec: L04, L05, L12, L14, L16–L20. 16 Dec: L03, L21–L34 |
| replied | 1 | L13 Delile |
| bounced | 1 | L02 Supply Bridge (site also lists an untested partners@ address) |
| new (ready to send) | 13 | L39–L51 |
| research (no usable contact yet) | 11 | L01, L06–L09, L11, L15, L35–L38 |
| do_not_contact | 1 | L10 Excellia (dermal fillers, not cosmetics) |
| sample | 5 | S1–S5, fictional test rows |

`observed_sfda_hook` is `claims`, `ampoule` or `ghad`, optionally followed by `: <detail>`; the generator picks the email from it.

## Sending accounts

- **youssefelawny@gmail.com** sent everything so far (26 emails). Replies and bounces arrive there. Follow-ups to those 26 must go from this account, as replies in the same thread.
- **wassjoee@gmail.com** is the account for all *new* outreach from now on. `.env.example` already points at it.
- **Open question:** the wassjoee account shows the name "Joe Wassef" while emails are signed "Youssef". Ask Youssef whether to rename the account or change the signature before sending from it.

## Open work, in order

1. **Send L39–L51** (13 leads) from wassjoee@gmail.com once the name question is settled.
   `python3 mailer.py --dry-run` → check `outbox_preview.md` → `python3 mailer.py --send`.
2. **Delile (L13)** — the owner replied on 15 Dec wanting the free review of five products. Youssef replied on 16 Dec and promised:
   - review covers labels and website claims; AI does the first pass and Youssef reviews every finding;
   - no validated accuracy rate yet (pre-launch);
   - each issue cites the regulation and comes with a suggested correction;
   - **report within 5 working days of receiving packaging photos** (asked for photos with readable ingredient lists, and which variant: Fresh / Chic / Retro).
   A first-pass review of the website claims exists in `outreach/teardowns/delile_first_pass.md` (local file, not in git). Watch the youssefelawny inbox for the photos, then finish labels and verify the High items against the regulation text.
3. **Day 4 follow-ups:** due 19 Dec (15 Dec batch) and 20 Dec (16 Dec batch). **Day 9:** 24 and 25 Dec. Templates in `followup_templates.md`. Skip anyone who replied or bounced.
4. **Check for replies and bounces** in the youssefelawny inbox before each follow-up round; update `leads.csv`.
5. **More leads:** fill in the `research` rows, and look at candidates not yet opened: 7-herbs.com, naturalsoapsa.com, gaudiabeauty.com, naqaa-1.com, nurivasa.com, khesal-sa.com, care-ksa.com, velyvelysa.com, treat.inc. (No email on the homepage of: atheeth22.com, etenbrand.com, elixirablooms.com, nh-cosmetics.com, topderm.net.) Zid/Salla stores often expose the store email in page JSON (`"email":"..."`) or a `mailto:` link.

## Running the mailer locally

```
cd outreach
cp .env.example .env      # then put the 16-character Gmail app password in .env
python3 mailer.py --check-smtp
python3 mailer.py --dry-run
python3 mailer.py --send                  # asks y/N per email
python3 mailer.py --send --approved-only  # one confirmation for status=approved rows
```

An app password is created at myaccount.google.com → Security → 2-Step Verification → App passwords. It is not the account password.

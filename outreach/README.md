# Fern outreach

Plain-text cold outreach for the free "Fern Pre-GHAD Risk Teardown". Python 3.9+, standard library only.

| File | Purpose |
|---|---|
| `leads.csv` | Lead list. `status`: research (needs a contact/check) / new / approved / sent / replied / do_not_contact / bounced / sample |
| `email_generator.py` | Builds each email (50–110 words, lint for hype words/HTML) |
| `mailer.py` | Dry-run by default; Gmail SMTP sending behind confirmations and caps |
| `followup_templates.md` | Day 4 and Day 9 follow-ups |

`observed_sfda_hook` = `claims`, `ampoule` or `ghad`, optionally followed by `: <specific detail>`,
e.g. `claims: calms acne-prone skin` or `ampoule: 7-day vitamin C ampoule kit`.

```bash
cp .env.example .env          # fill in GMAIL_APP_PASSWORD and SENDER_NAME
python mailer.py --check-smtp # verifies login, sends nothing
python mailer.py              # dry run -> outbox_preview.md
python mailer.py --include-samples   # also preview the fictional sample rows
python mailer.py --preview-all       # preview every row incl. research leads
python mailer.py --send       # per-email [y/N]
python mailer.py --send --approved-only   # only status=approved, one batch confirmation
```

Guardrails: 15 sends/day max, random 60–120 s between sends, skips sent/replied/do_not_contact/bounced/sample/research,
writes `status=sent` and `sent_at` back to `leads.csv` after each send and appends to `send_log.csv`.

"""Fern outreach mailer — dry-run by default.

Usage:
  python mailer.py                      # dry run (default): print + write outbox_preview.md, sends nothing
  python mailer.py --check-smtp         # log in to Gmail SMTP and log out, sends nothing
  python mailer.py --send               # interactive: shows each email, asks [y/N] per email
  python mailer.py --send --approved-only   # batch: only status=approved rows, one confirmation up front

Guardrails:
  * hard cap of 15 sends per calendar day (counted from sent_at in leads.csv + send_log.csv)
  * random 60–120 s delay between sends
  * skips status sent / replied / do_not_contact / bounced / sample / research, and rows without an email
  * refuses to send if the signature still has the [My Name] placeholder or the email fails lint
  * writes status=sent and sent_at back to leads.csv after every successful send
"""

from __future__ import annotations

import argparse
import csv
import os
import random
import smtplib
import ssl
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

from email_generator import NAME_PLACEHOLDER, generate

HERE = Path(__file__).resolve().parent
LEADS = HERE / "leads.csv"
SEND_LOG = HERE / "send_log.csv"
PREVIEW = HERE / "outbox_preview.md"
ENV_FILE = HERE / ".env"

DAILY_CAP = 15
DELAY_RANGE = (60, 120)
SKIP_STATUSES = {"sent", "replied", "do_not_contact", "bounced", "sample", "research"}
SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 587


# ---------- config ----------
def load_env(path: Path = ENV_FILE) -> None:
    """Minimal .env reader (no dependency). Existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def creds() -> tuple[str, str]:
    user = os.environ.get("GMAIL_USER", "").strip()
    pw = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not user or not pw:
        sys.exit(f"Missing GMAIL_USER / GMAIL_APP_PASSWORD. Copy .env.example to {ENV_FILE} and fill it in.")
    return user, pw


# ---------- leads ----------
def read_leads() -> tuple[list[str], list[dict]]:
    with LEADS.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def write_leads(fields: list[str], rows: list[dict]) -> None:
    tmp = LEADS.with_suffix(".csv.tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(LEADS)  # atomic: a crash never leaves a half-written leads.csv


def sent_today(rows: list[dict]) -> int:
    today = datetime.now().date().isoformat()
    ids = {r["id"] for r in rows if (r.get("sent_at") or "").startswith(today)}
    if SEND_LOG.exists():
        with SEND_LOG.open(newline="", encoding="utf-8") as f:
            ids |= {r["id"] for r in csv.DictReader(f) if r["sent_at"].startswith(today)}
    return len(ids)


def log_send(lead: dict, subject: str, ts: str, message_id: str) -> None:
    new = not SEND_LOG.exists()
    with SEND_LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["id", "company_name", "email", "subject", "sent_at", "message_id"])
        w.writerow([lead["id"], lead["company_name"], lead["email"], subject, ts, message_id])


def eligible(row: dict, approved_only: bool) -> tuple[bool, str]:
    status = (row.get("status") or "").strip().lower()
    if status in SKIP_STATUSES:
        return False, f"status={status}"
    if not (row.get("email") or "").strip():
        return False, "no email"
    if approved_only and status != "approved":
        return False, f"status={status or 'blank'} (not approved)"
    return True, ""


# ---------- output ----------
def render(lead: dict, email: dict, to_addr: str) -> str:
    flags = "; ".join(email["problems"]) or "OK"
    return (
        f"## {lead['id']} — {lead['company_name']}\n\n"
        f"- To: {lead.get('contact_name') or '(no name)'} <{to_addr}> — {lead.get('contact_role', '')}\n"
        f"- Hook: {lead.get('observed_sfda_hook', '')} | Status: {lead.get('status', '')}\n"
        f"- Body words: {email['words']} | Lint: {flags}\n\n"
        f"```text\nSubject: {email['subject']}\n\n{email['text']}```\n"
    )


def build_message(sender: str, sender_name: str, lead: dict, email: dict) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((f"{sender_name} (Fern)", sender))
    msg["To"] = formataddr((lead.get("contact_name", "").strip(), lead["email"].strip()))
    msg["Subject"] = email["subject"]
    msg["Message-ID"] = make_msgid(domain=sender.split("@")[-1])
    msg.set_content(email["text"])  # text/plain only
    return msg


# ---------- modes ----------
def check_smtp() -> None:
    user, pw = creds()
    print(f"Connecting to {SMTP_HOST}:{SMTP_PORT} as {user} ...")
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
        s.starttls(context=ssl.create_default_context())
        s.login(user, pw)
        s.noop()
    print("SMTP login OK. No email was sent.")


def dry_run(rows: list[dict], sender_name: str | None, include_samples: bool) -> None:
    parts = [f"# Outbox preview — {datetime.now():%Y-%m-%d %H:%M}\n\nDRY RUN: nothing was sent.\n"]
    shown = 0
    for r in rows:
        ok, why = eligible(r, approved_only=False)
        status = (r.get("status") or "").strip().lower()
        if not ok and not (include_samples == "all" and status in {"sample", "research"}) \
                and not (include_samples is True and status == "sample"):
            print(f"skip {r['id']} {r['company_name']}: {why}")
            continue
        e = generate(r, sender_name)
        block = render(r, e, r["email"] or "(email needed)")
        print("\n" + block)
        parts.append(block)
        shown += 1
    PREVIEW.write_text("\n".join(parts), encoding="utf-8")
    print(f"\n{shown} email(s) previewed -> {PREVIEW}. Nothing sent.")


def send(fields: list[str], rows: list[dict], sender_name: str, approved_only: bool) -> None:
    if not sender_name or sender_name == NAME_PLACEHOLDER:
        sys.exit("Set SENDER_NAME in .env (or pass --name) before sending.")
    user, pw = creds()

    already = sent_today(rows)
    remaining = DAILY_CAP - already
    if remaining <= 0:
        sys.exit(f"Daily cap reached ({already}/{DAILY_CAP} sent today). Try tomorrow.")

    queue = []
    for r in rows:
        ok, why = eligible(r, approved_only)
        if not ok:
            print(f"skip {r['id']} {r['company_name']}: {why}")
            continue
        e = generate(r, sender_name)
        if e["problems"]:
            print(f"skip {r['id']} {r['company_name']}: lint failed: {'; '.join(e['problems'])}")
            continue
        queue.append((r, e))
    queue = queue[:remaining]
    if not queue:
        print("Nothing to send.")
        return

    print(f"\n{len(queue)} email(s) queued; {already}/{DAILY_CAP} already sent today.")
    if approved_only:
        for r, e in queue:
            print(render(r, e, r["email"]))
        if input(f"Send these {len(queue)} approved email(s) from {user}? [y/N] ").strip().lower() != "y":
            print("Aborted. Nothing sent.")
            return

    smtp = None
    sent = 0
    try:
        for i, (r, e) in enumerate(queue):
            if not approved_only:
                print("\n" + render(r, e, r["email"]))
                ans = input(f"Send to {r['email']}? [y/N/q] ").strip().lower()
                if ans == "q":
                    break
                if ans != "y":
                    print("skipped.")
                    continue
            if sent > 0:
                delay = random.randint(*DELAY_RANGE)
                print(f"waiting {delay}s before next send ...")
                time.sleep(delay)
            if smtp is None:
                smtp = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30)
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(user, pw)
            msg = build_message(user, sender_name, r, e)
            smtp.send_message(msg)
            ts = datetime.now().isoformat(timespec="seconds")
            r["status"], r["sent_at"] = "sent", ts
            write_leads(fields, rows)  # persist after every send
            log_send(r, e["subject"], ts, msg["Message-ID"])
            sent += 1
            print(f"SENT {r['id']} -> {r['email']} at {ts} ({already + sent}/{DAILY_CAP} today)")
    except KeyboardInterrupt:
        print("\nInterrupted.")
    finally:
        if smtp is not None:
            try:
                smtp.quit()
            except Exception:
                pass
    print(f"\nDone. {sent} sent this run.")


def main() -> None:
    p = argparse.ArgumentParser(description="Fern outreach mailer (dry-run by default)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview only (default)")
    mode.add_argument("--send", action="store_true", help="actually send, with confirmation")
    mode.add_argument("--check-smtp", action="store_true", help="verify Gmail login, send nothing")
    p.add_argument("--approved-only", action="store_true", help="with --send: batch only status=approved rows")
    p.add_argument("--include-samples", action="store_true", help="with dry run: also preview status=sample rows")
    p.add_argument("--preview-all", action="store_true", help="with dry run: also preview research and sample rows")
    p.add_argument("--name", help="sender first name for the signature (overrides SENDER_NAME)")
    a = p.parse_args()

    load_env()
    sender_name = a.name or os.environ.get("SENDER_NAME") or None

    if a.check_smtp:
        check_smtp()
        return
    fields, rows = read_leads()
    if a.send:
        send(fields, rows, sender_name, a.approved_only)
    else:
        dry_run(rows, sender_name, "all" if a.preview_all else a.include_samples)


if __name__ == "__main__":
    main()

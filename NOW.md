---
repo: krishanraja/lozatron
product: Lozatron
as_of: 2026-12-21
head: 2b0c9cc
lifecycle: live
production_url: none
state_doc: README.md
history_log: docs/history/LOG.md
truth_files: [docs/NORTH_STAR.md]
authority_order: [docs/NORTH_STAR.md, README.md]
steward: https://github.com/krishanraja/ai-harness/blob/main/docs/steward/RUNBOOK.md
---

# Lozatron: where it is right now

## What it is

A daily creator-business brief for Lauren at The Publish Press, being handed over so that she runs it herself.

## Who it is for and why it matters for Mindmake

Lauren. The aim now is that she runs, changes and upgrades it herself.

## Where it is right now (as of 2026-12-21)

<!-- north-star-state {"week_of": "2026-12-21", "week_target": 100.0, "current": 0, "current_as_of": "2026-10-23", "current_source": "README: production runs on Krish's accounts", "urgency": 5, "urgency_reason": "deadline 2026-11-23 missed; last reading 0%, from 2026-10-23"} --> **North Star number: U5, stalled.** Share of Lozatron's runtime and controls in Lauren's own accounts and run by her alone, with no help from Krish: 0% at the last reading (23 October 2026), against 100% this week. The deadline, 23 November 2026, was missed. The handover checklist the number is read from does not exist yet, so writing it comes first.

- **Handover: not started, as far as this repository shows.** The live path runs on Krish's server and the switched-off one in Krish's GitHub (checked 2026-12-21). Nothing records a part moved to Lauren.
- **Delivery: unverified since 2026-11-14.** The brief goes out by Telegram from an OpenClaw agent on Krish's server. The watchdog last confirmed a delivery on 14 November 2026; the server moved that night and GitHub has not reached it since (`docs/KEYS.md`).
- **The emailed brief is switched off.** `briefings.yml` is disabled in GitHub; last send 2026-10-12. Its code and tests are kept ready (405 pass, 2026-12-21).
- **Learning is off in practice: no scheduled run has succeeded.** `learn.yml` fails daily for want of two secrets (`README.md`, "How the brief learns").

## What changed recently

- 2026-12-21 **The documents now say which path really sends the brief.** The README still described the September set-up, email from GitHub Actions, while delivery had gone back to the server in October. Anyone trusting it could have re-enabled the workflow and sent Lauren two briefs a day.

## What is next and what is waiting on Krish

- Next (2026-12-21): any session writes `docs/HANDOVER.md`, one row for each part Lauren needs (repository, schedule, delivery account, model keys, source keys, feedback store, off switch) with who holds it today and the step that moves it. Proof: the file is on `main` and the first line under "Where it is right now" carries a reading counted from it.
- Hold: GitHub cannot reach the server, so nothing here can confirm today's brief, and a key changed in GitHub does not arrive. Krish, or a session with server access, clears it with the steps at the top of `docs/KEYS.md`; the proof is `delivered_today` in the watchdog log.
- Hold: learning. Krish clears it by adding `SUPABASE_URL` and `LOZ_SIGNAL_READ_KEY` as repository secrets, or by pausing `learn.yml` until the emailed brief is back.
- Hold: the clock list in `krishanraja/ai-harness` (`scripts/vps/clock.json`) still names `briefings.yml` at 09:00 ET, so enabling the workflow would send at once. A session in that repository clears it by removing the entry, or Krish keeps it on purpose for the day the email path returns.
- North Star check (2026-12-21): recalibration proposed. The 23 November 2026 deadline was missed and the handover checklist the number is read from was never written; Krish decides whether to set a new date once the checklist gives an honest starting point.

## Read next

- `docs/NORTH_STAR.md`: the North Star, its number and its weekly ladder.
- `README.md`: which path sends the brief, and how the email pipeline works.
- `docs/KEYS.md`: the server path, its keys and its guards.
- `docs/history/LOG.md`: what was true before.

## Do not trust

- `docs/MIGRATION.md` and `docs/VPS-RETIREMENT-2026-09-20.md`: superseded 2026-10-13. They say the server is retired and Telegram is gone. `README.md`, "What sends the brief today", replaces them.
- A green **VPS watchdog** run: it finishes green when the server does not answer, and when it starts too late to ask.

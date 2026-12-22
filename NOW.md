---
repo: krishanraja/lozatron
product: Lozatron
as_of: 2026-12-22
head: see git log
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

## Where it is right now (as of 2026-12-22)

<!-- north-star-state {"week_of": "2026-12-21", "week_target": 100.0, "current": 0, "current_as_of": "2026-12-22", "current_source": "docs/HANDOVER.md: 0 of 12 parts held by Lauren", "urgency": 5, "urgency_reason": "deadline 2026-11-23 missed; 0 of 12 parts moved"} --> **North Star number: U5, stalled.** Share of Lozatron's runtime and controls in Lauren's own accounts and run by her alone, with no help from Krish: 0% (0 of 12 parts, counted on 22 December 2026 from `docs/HANDOVER.md`), against 100% this week. The deadline, 23 November 2026, was missed.

- **Handover: not started, as far as this repository shows.** The live path runs on Krish's server and the switched-off one in Krish's GitHub (checked 2026-12-21). Nothing records a part moved to Lauren; two parts have a holder nobody has written down.
- **Delivery: unverified since 2026-11-14.** The brief goes out by Telegram from an OpenClaw agent on Krish's server. The watchdog last confirmed a delivery on 14 November 2026; the server moved that night and GitHub has not reached it since (`docs/KEYS.md`). The watchdog now fails while that lasts, so its red runs are real.
- **The emailed brief is switched off.** `briefings.yml` is disabled in GitHub; last send 2026-10-12. Its code and tests are kept ready (438 pass, 2026-12-22).
- **Learning is off in practice: no scheduled run has succeeded.** `learn.yml` fails daily for want of two secrets (`README.md`, "How the brief learns").

## What changed recently

- 2026-12-22 **Failures that used to look green now show.** The watchdog fails when the server does not answer, and a run delayed past midnight checks yesterday's brief instead of nothing. A refused feedback read fails the learning run, the first learned profile is kept instead of thrown away, and an alert Telegram refuses is no longer counted as sent. Tests now run on every pull request (`ci.yml`).
- 2026-12-22 **The handover checklist exists.** `docs/HANDOVER.md` lists 12 parts, who holds each and the step that moves it, so the North Star number is counted instead of recalled.
- 2026-12-21 **The documents now say which path really sends the brief.** The README still described the September set-up, email from GitHub Actions, while delivery had gone back to the server in October. Anyone trusting it could have re-enabled the workflow and sent Lauren two briefs a day.

## What is next and what is waiting on Krish

- Next (2026-12-22): Krish asks Lauren which GitHub and Google accounts she will run Lozatron from. Those two open parts 1 and 5 of `docs/HANDOVER.md`, and everything else waits on them. Proof: both account rows name her as the intended holder.
- Hold: GitHub cannot reach the server, so nothing here can confirm today's brief, and a key changed in GitHub does not arrive. Krish, or a session with server access, clears it with the steps at the top of `docs/KEYS.md`; the proof is a green watchdog run. The same visit should run `ops/vps/install.sh`, which brings the server's own guard up to date.
- Hold: learning. Krish clears it by adding `SUPABASE_URL` and `LOZ_SIGNAL_READ_KEY` as repository secrets, or by pausing `learn.yml` until the emailed brief is back.
- Hold: the clock list in `krishanraja/ai-harness` (`scripts/vps/clock.json`) still names `briefings.yml` at 09:00 ET, so enabling the workflow would send at once. A session in that repository clears it by removing the entry, or Krish keeps it on purpose for the day the email path returns.
- North Star check (2026-12-22): recalibration proposed. The 23 November 2026 deadline was missed. The checklist now gives an honest starting point, 0 of 12, so Krish can set a new date.

## Read next

- `docs/NORTH_STAR.md`: the North Star, its number and its weekly ladder.
- `README.md`: which path sends the brief, and how the email pipeline works.
- `docs/HANDOVER.md`: the 12 parts, who holds each, and the order to move them in.
- `docs/KEYS.md`: the server path, its keys and its guards.
- `docs/history/LOG.md`: what was true before.

## Do not trust

- `docs/MIGRATION.md` and `docs/VPS-RETIREMENT-2026-09-20.md`: superseded 2026-10-13. They say the server is retired and Telegram is gone. `README.md`, "What sends the brief today", replaces them.
- A green **VPS watchdog** run from before 2026-12-22: it finished green when the server did not answer, and when it started too late to ask.

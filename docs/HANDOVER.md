# Handover checklist

Status: Current
Last verified: 2026-12-22, against this repository, its workflow list and `docs/KEYS.md`. Nothing on the server or in any account was opened.

The North Star number is read from this page: **parts held by Lauren, divided by all parts.** A part counts as hers only when it sits in an account she owns and she can change it without Krish. A part whose holder is unknown does not count as hers.

**Reading on 2026-12-22: 0 of 12, so 0%.** Ten parts are held by Krish. Two have a holder this repository does not record.

| # | Part | What it does | Held today by | Evidence | The step that moves it |
|---|---|---|---|---|---|
| 1 | Repository | The code, the rules and the history | Krish | `krishanraja/lozatron` | Transfer it, or fork it, to a GitHub account Lauren owns |
| 2 | Brief writer and its schedule | Writes the brief at 15:00 London each day | Krish | The agent on his server, `docs/KEYS.md` | Retire it once the GitHub path (part 3) has sent from her account. Never run both |
| 3 | Emailed pipeline and its schedule | The path that can move: GitHub Actions, 09:00 Eastern | Krish | `briefings.yml`, switched off in his repository | Runs in her repository after part 1, with parts 5 to 7 in place |
| 4 | Telegram sender | The bot account that messages her | Unknown | The brief goes out by Telegram; no file says who owns the bot | Not needed once email is on. Otherwise Krish records who owns it |
| 5 | Email sending account | The Google account and its login keys | Unknown | `GOOGLE_*` secret names in `briefings.yml`; the account behind them is not recorded | Lauren connects a Google account she owns and saves the four keys in her repository |
| 6 | Model keys and their bills | Pay for the writing | Krish | `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY` in his repository and on his server | Lauren opens one model account with a spending limit and saves its key |
| 7 | News source keys | NewsAPI and Apify | Krish | `NEWSAPI_KEY`, `APIFY_TOKEN` in his repository | Lauren opens both, or runs on the free feeds alone, which the code supports |
| 8 | Feedback store | Keeps her "More like this" and "Not for me" taps | Krish | A `lozatron` schema inside a database that holds his other work | Create a small database she owns and run the same function there |
| 9 | Feedback page | Where the taps, and later her notes, land | Krish | `supabase/functions/loz-signal`; the page in `web/` is not live | Deploy `web/` in her account and point `LOZ_SIGNAL_URL` at it |
| 10 | Off switches | Stop the brief | Krish | The job on his server; `LOZATRON_ENABLED` and `READER_DELIVERY_ENABLED` in his repository | Move with parts 1 to 3. She turns it off once and on again to prove it |
| 11 | Failure alerts | Say when a brief did not go out | Krish | `vps-watchdog.yml` and the server guard message him only | GitHub's own failure emails go to her after part 1 |
| 12 | Changing the brief | Topics, tone, sources, tests | Krish | Every change so far was made from his side | She makes one real change herself, start to finish, with this repository's tests passing |

## Order that never sends two briefs

1. Parts 1, 5, 6 and 7: her repository can run, with `LOZATRON_ENABLED` unset so nothing sends.
2. A dry run of `briefings.yml` in her repository, which sends nothing.
3. Switch off the brief on the server, then switch on `briefings.yml` in hers. In that order, on the same day.
4. Parts 8, 9, 11 and 12.
5. Part 2 is retired and part 4 is closed.

## Decisions that are Krish's

- The date. The first deadline, 23 November 2026, was missed and `docs/NORTH_STAR.md` still carries it.
- Whether Lauren wants to run it by email from her own GitHub account, or some other way. Nothing in this repository records her answer.

## Keeping the reading honest

Any session may update a row when it has seen the evidence, and then recounts. Change the reading here and the first line under "Where it is right now" in `NOW.md` together.

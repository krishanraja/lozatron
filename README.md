# Lozatron

Lozatron is a daily creator-business brief for Lauren. This repository exists to
hand it over: Lauren runs, changes and upgrades it herself, in her own accounts,
without Krish. The number and its deadline are in
[docs/NORTH_STAR.md](docs/NORTH_STAR.md); the latest reading and the next step
are in [NOW.md](NOW.md).

The parts to move, and who holds each one today, are in
[docs/HANDOVER.md](docs/HANDOVER.md).

## What sends the brief today

Checked on 2026-12-21. There are two delivery paths, and only one may be on.

| Path | State | Evidence |
|---|---|---|
| OpenClaw agent on Krish's always-on server, by Telegram, 15:00 London | **The live path** | Last confirmed delivery 2026-11-14, by the watchdog. The server moved that night and the watchdog has not reached it since, so delivery after that date is unverified. See [docs/KEYS.md](docs/KEYS.md) |
| `briefings.yml` on GitHub Actions, by Gmail, 09:00 ET | **Switched off** in GitHub | Last send 2026-10-12, last run 2026-10-13 |

**Do not re-enable `briefings.yml` while the server path is on**: Lauren would get
two briefs a day. It is the path that can move into Lauren's own accounts, so the
code, tests and rules below are kept ready. Everything from here down describes
that GitHub Actions pipeline as it behaves when it is on.

## Who this is for

Lauren is President of The Publish Press. She publishes creator-economy news
for a living, so a brief that re-reports it is a worse version of her own
product. What this exists to give her is the half she cannot get from her own
newsroom: the business events that matter to her, and the **mechanics**
underneath them -- how a media business actually works, and what is worth
borrowing.

Everything below follows from that, and from Lauren's own feedback rules. The
rules file itself is not in this repository; what the code enforces of them is in
`src/lozatron/core.py`, `src/lozatron/analyst.py` and the tests.

## What runs

**One brief a day, 09:00 `America/New_York`.** Nothing else. Three slots plus
sixteen breaking checks was an assumption nobody made, and it produced a flood
of low-quality mail; breaking-news is retired. The slot ledger means a delayed
or repeated run still yields exactly one email, and a fail-closed ceiling in
`state/delivered.json` caps the day at two whatever else is misconfigured.

**Two tracks, which never compete.**

- *News* -- 17 trade feeds plus seven NewsAPI searches, 48-hour window, at most
  ten stories, two per outlet. Rule 4 governs it: deals, funding, platform
  economics, monetization, agencies, regulation with commercial impact. It
  rejects explainers and commentary, and that has not been relaxed.
- *Mechanics* -- five media-business publications (Nieman Lab, Press Gazette,
  A Media Operator, Digital Content Next, Simon Owens), seven-day window,
  capped at two, one per outlet, omitted entirely when nothing clears. These
  publish weekly, so a news-shaped freshness window would never surface them.
  It has its own gate: a media-business vocabulary rather than a creator one,
  because these say "publishers" and "monetize", never "creator".

Mechanics never counts toward the empty-brief check. A day with no
creator-business news is a quiet day, and last Tuesday's essay is not a reason
to send anyway.

**Social is commentary, never a story.** A post is one person's opinion; it is
not reporting. Social is excluded from clustering outright, so it cannot become
a numbered entry even by accident. It reaches the brief two ways, both
aggregate: attached to a story as a count of who is discussing it, without
changing that story's rank; or, when three or more *distinct* accounts converge
on a theme with nothing reported behind it, as one line under "Being discussed
· unconfirmed". Distinct accounts, not posts -- one person posting six times is
one person, which is how a single thread becomes a "trend".

**The mandate gate reads the article, not the publisher's footer.** Feeds
append "follow us on Instagram and YouTube · subscribe to our newsletter ·
we're hiring" to every item, and matching a creator term anywhere in that text
let general-interest feeds pass on their own chrome: measured live, all three
Axios stories that cleared the old gate were political. The creator term must
now be in the headline, and business terms are matched against the first 400
characters of the summary.

**Reddit and YouTube channel RSS were removed on evidence.** Reddit supplied
125 of 373 pool items and nothing it surfaced was ever corroborated, which is
the bar Lauren's own rule sets. YouTube channel RSS returns the last fifteen
uploads regardless of age; the one item that reached her was a sponsored post.

Everything else holds: deterministic freshness, mandate and duplicate gates;
clustering, corroboration and the per-outlet cap unconditional in code with no
flag able to switch them off; Gmail delivery only after tests and credential
verification pass; delivery state committed only after Gmail returns a message
id.

## Which sources earn their place

`state/source_yield.json` records, per source per day, how many items were
fetched, how many were fresh, how many cleared the gate and how many were
delivered. The weekly cost email reports the table and names any source
fetched all week that delivered nothing.

A week in which the emailed pipeline never ran is reported as "Not measured",
not as $0.00. The report never includes what the server path spends.

This exists because the question had no answer that did not involve a human
re-running measurements by hand -- which is how Kajabi sat in the list
contributing nothing, and how a feed serving a leading newline before its XML
declaration hid thirty live items behind the single word `ParseError` in a
swallowed error list. Counts only: no titles, no URLs, nothing about what
Lauren read.

## How Lauren talks back

She asked on 5 October 2026: "is there anyway for me to interact with the AI? I
prefer chatting to it and being able to have some control in pushing it to
gather stories", and "this view introduces friction where I need to go through
you." Until then every route into Lozatron went through Krish.

Every emailed story carries two one-tap verdicts, **More like this** and **Not
for me**. The tap itself records the verdict and answers with one plain sentence.
Nothing is read from an inbox, so no instruction has to be guessed out of prose.

**Telling Lozatron what to chase is built and not live.** It needs a page that
accepts a note, and Supabase serves this function as plain text. The page is
ready in `web/`; deploying it and pointing `LOZ_SIGNAL_URL` at it gives the notes
channel a home. `_ask_block` in `src/lozatron/render.py` returns nothing until
then; restoring it puts the invitation back in the brief.

- Endpoint: `supabase/functions/loz-signal`, a Supabase edge function.
- Storage: `lozatron.signals`, written through `public.loz_record_signal`, a
  SECURITY DEFINER function granted to `service_role` alone. The RPC exists
  because the `lozatron` schema is deliberately not exposed over the project
  API, and widening the exposed-schema list for one insert would put a private
  schema on a public surface.
- The service key stays server side. An anon key on this project reaches
  mind/make OS tables, so no browser may ever hold one.
- The links are unsigned, which is a real trade-off rather than an oversight.
  The brief renders in GitHub Actions with no signing secret shared with the
  function. The endpoint bounds the damage instead: four known actions, a
  bounded note, and only an edition id matching `core.EDITION_ID_RE` and dated
  inside the retention window. The worst case is a junk preference row in a
  table nothing acts on automatically.
- If the write fails, the reply says nothing was recorded and asks her to tap
  again, rather than losing it silently.

**The edition id is a contract across three codebases**: `core.EDITION_ID_RE`
is the source of truth, the edge function and the SQL function each hold a
mirror of it, and both carry a comment saying so. They disagreed once already
and every feedback button on a manually sent edition returned "expired".

## Sending a test

**Krish approves every test before Lauren sees one.** This is a standing rule,
not a preference, and it has been broken once.

There is exactly one approved way to send a test: dispatch `preview.yml`. It
addresses `LOZ_OPS_EMAILS` only, never resolves the brief's recipients, never
reads or writes the delivery ledger, and prefixes the subject `[PREVIEW]`.
`app.preview` also calls `gmail.assert_not_reader`, which fails the run rather
than sending if the ops list ever resolves to a reader address -- the hole that
would open the day somebody adds Lauren to `LOZ_CC_EMAILS`.

**Never dispatch `briefings.yml` with `dry_run=false` as a test.** That is the
real delivery path and it goes to Lauren. This is how the rule was broken on
6 October: no code path misbehaved, the wrong workflow was dispatched. Nothing
in the code can prevent that, because sending to her is that workflow's job.

After any run that sends, verify what actually landed before reporting it.
Cancelling a workflow does not recall an email: on 6 October a run was
cancelled seconds after the send had already completed, and the cancellation
was reported as having stopped it. Read the recipient list on the sent message,
not the run's status.

## How the brief learns

**Not learning yet.** Every scheduled run has failed since 2026-10-07 (checked
2026-12-21) because the two secrets named below are missing, so there is no
`state/profile.json`. To clear it, Krish mints the reader token with
`scripts/mint_reader_token.py` and adds both secrets; the proof is a green
`learn.yml` run. New taps also need the emailed brief, which is off.

`learn.yml` is scheduled for 05:40 UTC daily (01:40 ET): after the day's taps have
landed, hours before the 09:00 ET brief reads the result. It folds Lauren's
"More like this" and "Not for me" taps into `state/profile.json`, which nudges
`core.relevance`.

It applies automatically, with no pull request. That reverses an earlier
decision in this repo's plan, and the reversal is only defensible because the
loop cannot drift far or invisibly:

- Each weight is clamped to ±2, and the total adjustment to any one story to
  ±3, against a base relevance that runs 4 to 12. The profile reorders the
  brief and can move a marginal story across the floor. It cannot dominate the
  score, and no volume of feedback drives a story to zero.
- A term moves one step per run, so one afternoon of tapping cannot reshape
  the brief.
- A term needs four signals behind it before it moves at all. One tap is an
  accident. Below the threshold the loop does nothing, which is the correct
  output of a quiet week.
- The profile is committed, so every change is a diff attributable to the run
  that made it, and a bad week is `git revert`.
- It never touches the mechanics track. A few taps on essays would otherwise
  delete a section of the product; whether mechanics earns its place is a
  judgement for a person.
- It learns only from `more` and `less`. `keep` is a bookmark, and `ask` is a
  sourcing request rather than a ranking one.

`lozatron --learn` reads no sources and cannot reach `gmail.send`, so a
learning failure can never produce a missing or broken brief. On an
unreachable Supabase, or a refused key, it reports `read_error`, leaves the
profile alone and fails the run.

**It needs `SUPABASE_URL` and `LOZ_SIGNAL_READ_KEY` as repository secrets.**
If they are absent the loop can read nothing. Rather than report success and
appear to work for weeks while learning nothing, a missing credential fails
the run with a named error. That is safe to fail loudly: this workflow sends
no email and gates no brief. A red tick on `learn.yml` means the loop is not
wired up or could not read; a green one with `signals_read: 0` just means nobody
tapped.

`LOZ_SIGNAL_READ_KEY` is deliberately **not** the service key. Lozatron lives
in a `lozatron` schema inside the Mindmaker OS project, and `service_role`
there bypasses RLS on every table in it — contacts, `app_secrets`,
`contact_intelligence`. Putting that into a public repository's Actions
secrets to power one read-only function is not a trade worth making.

So the token carries the `lozatron_reader` Postgres role: `NOLOGIN`,
`NOINHERIT`, no role memberships, `EXECUTE` on `public.loz_recent_signals` and
no table privileges. Verified live — it returns the signals, and is denied on
both `lozatron.signals` and `public.contact_intelligence`.

Mint it with `scripts/mint_reader_token.py`, which needs the project's JWT
secret. **Run that locally and never paste the JWT secret anywhere** — it
signs any role, including `service_role`, with any expiry. The script keeps it
on your machine and prints only the scoped token.

One caveat, recorded rather than hidden: 241 functions in `public` carry
Postgres's default `EXECUTE` grant to `PUBLIC`, and `USAGE` on schema `public`
is likewise granted to `PUBLIC`. A grant to `PUBLIC` cannot be revoked from a
single role, so `lozatron_reader` can call those functions. It is not a new
exposure — the project's anon key can already call all of them — but it means
this credential is bounded by *what any anonymous caller can already do*,
plus one read, rather than by one read alone. Narrowing it further means
revoking default `PUBLIC` grants across the OS, which is a decision for the
OS, not for Lozatron.

## The kill switch

`READER_DELIVERY_ENABLED` in `src/lozatron/gmail.py` decides whether the brief
reaches the reader. Set it to `False` and `recipients()` returns the ops
address and only the ops address, whatever `LOZ_RECIPIENT_EMAILS` says; the
run still happens, still renders, still records state, and the reader receives
nothing.

It is a code constant rather than a repository variable on purpose. On
2026-09-22 the reader was flooded because a safety rule lived in a workflow
variable that had been set on one of the two workflows that needed it, so the
other kept running the ungated path. A constant cannot be absent, cannot be
misspelled in one of two YAML files, and appears in the diff when it changes.

`tests/test_hard_stop.py` sets it both ways rather than relying on whichever
value ships today, so the mechanism stays proven in whichever state it is
currently in.

Backstopping it: `DeliveryState.MAX_SENDS_PER_DAY` caps the day at two emails,
counted in the committed ledger and checked immediately before `gmail.send`.
It bounds every path at once, so no future gate or flag can produce a flood
whatever else is misconfigured.

A dispatch a person made gets `MAX_MANUAL_SENDS_PER_DAY`, which is three. The
flood risk is in the automated paths — a schedule firing repeatedly, a rule
switched off by a missing variable, a knock that cannot see the ledger — and a
person forcing one named send is accountable in a way none of those are. It is
raised, not removed, so an unbounded manual path cannot reinvent the flood.

The VPS clock dispatches via `workflow_dispatch` and is deliberately **not**
counted as manual: it stands in for the schedule, and letting it inherit the
human ceiling would give an automated path the one exemption written for a
person. That is the same mistake as the original flood, where a safety rule
was wired into one of the two workflows that needed it.

## Delivery slots

GitHub's scheduler is best-effort: observed runs on this repository arrive
between 22 minutes and more than seven hours after their nominal time, and some
are dropped outright. Scheduled briefings therefore do not ask "what hour is
it?" — they ask which Eastern slot is still outstanding and deliver that. A
delayed run still delivers. A slot already recorded in `state/delivered.json`
cannot fire twice.

The window runs from 09:00 to 21:00 ET: it is sized to "is this still today's
brief?", not to the last delay anyone measured. It used to be sized to the
delay, and that failed three days running in September 2026 — 200 minutes
closed before the runs of 22 and 23 September arrived, and 360 closed an hour
before the run of 24 September did. Each time the run reported `not_due`, went
green and sent nothing. A brief that arrives mid-afternoon is late; a day with
no brief is broken.

The workflow knocks every hour at minute 23, from 13:23 to 02:23 UTC. Cron
hours are **always UTC** — Actions accepts a `timezone:` key and ignores it —
and minute 0 is avoided because it is when every cron on GitHub fires and the
queue is slowest. With a dozen knocks, one lands in the window however late the
queue runs; the slot ledger caps the result at one email, and a knock whose
slot is recorded exits in seconds. Each run checks out the branch tip rather
than the commit current when it was queued, so a knock queued behind a sending
run reads the slot that run just recorded.

**A miss fails loudly.** When a scheduled run finds the most recent slot's
window closed with nothing delivered, it reports `missed` and fails the job,
so GitHub's failure email says so instead of a green tick. The evening knocks
exist for exactly this. Recovery is a manual dispatch with `dry_run` off.

`tests/test_schedule.py` reads the workflow's own crons and checks, in both EDT
and EST, that several open the window and at least one runs after it closes,
because the two halves are edited months apart and a cron outside its window
fails silently.

**The punctual trigger is outside GitHub.** Even hourly knocks are a bet on
GitHub's queue: in the eight days to 3 October it started about four of the
fourteen a day. The VPS clock (`krishanraja/ai-harness`, `scripts/vps/clock.py`)
dispatches this workflow at 09:00 ET with `trigger=clock`, and a dispatched run
starts in seconds. A clock run obeys `LOZATRON_ENABLED` and the slot gate
exactly as a scheduled run does, so the clock and a late knock can never both
send; the knocks stay as the backup.

A person's `workflow_dispatch` (`trigger=manual`, the default) always bypasses
the gate, so a human can force a delivery. `LOZ_BRIEF_SLOTS_ET` overrides the
default, which is `9`.

**The ledger check tracks the code.** `tests/test_state_compat.py` runs against
the live `state/delivered.json` before every brief, and it used to accept only
versions 1 and 2. The first send after version 3 shipped wrote a version 3
ledger, and from then on the Test step failed every run: nothing went out from
25 September to 3 October. It now accepts any version from 1 up to
`DeliveryState.SCHEMA_VERSION`.

Each edition carries a deterministic `Message-ID`. The Gmail send is the one
call that is never retried on a timeout or server error, because either may
mean the message was already accepted; on an ambiguous failure the edition id is
probed instead, so a resend cannot put the brief in the inbox twice.

The repository variable `LOZATRON_ENABLED` must be `true` for scheduled and clock
runs of `briefings.yml` and for the scheduled cost report. It does not gate
`learn.yml` or the two VPS workflows. `briefings.yml` is also disabled in the
GitHub Actions settings, which stops every trigger, the clock and manual runs
included.

## The analysis layer

`LOZ_ANALYST` takes `off`, `shadow` or `live`. The code defaults to `off`;
`briefings.yml` sets `live` unless the repository variable says otherwise.

The model reasons; code decides. It is sent titles, outlets, summaries and an
integer age, never a URL and never a timestamp, so it cannot choose a link or
invent a date. It returns JSON against a strict schema, and a second validation
pass rejects any individual story containing markup, a link, a line break, an
unknown id, or a field that merely echoes its input. It does not choose what
ships, how many ship, or in what order: deterministic gates and `rank()` own
all three.

Two providers, one wall. `LOZ_ANALYST_PROVIDER` takes `anthropic` (the default,
and what runs) or `openai`, and selects the endpoint, the key, the model chain
and the default price per million together, so switching is one repository
variable rather than a commit. An unrecognised name falls back to the default
rather than raising. Both are called over the same stdlib HTTP layer as every
other dependency here.

| | `anthropic` | `openai` |
| --- | --- | --- |
| Key | `ANTHROPIC_API_KEY` | `OPENAI_API_KEY` |
| Models | `claude-opus-5`, `claude-sonnet-5` | `gpt-5`, `gpt-4.1`, `gpt-4o` |

Both keys are passed to the workflow whichever is selected, so a provider that
turns out substandard is reverted from the Actions settings page without
touching the code. `LOZ_ANALYST_MODELS` overrides the chain for whichever
provider is active; `LOZ_ANALYST_MODELS_ANTHROPIC` and `_OPENAI` override one
without touching the other. The preview workflow takes the provider as a
dispatch input, so both can be rendered and read side by side first.

Every failure degrades to the deterministic brief and names its reason in the
step summary: `auth_failed`, `quota_exhausted`, `model_not_found`,
`rate_limited`, `refused`, `truncated_response`, `schema_rejected`,
`render_shape_failed`. A retired model id moves to the next entry in
`LOZ_ANALYST_MODELS` rather than taking the run down. Spend is reserved before
the call and capped by `LOZ_LLM_DAILY_USD_CAP`; token counts come back on the
response and are recorded under the ledger's own prompt/completion names, so
runs recorded either side of a provider change stay comparable.

The retired breaking mode, still in the code and on no schedule, is always
deterministic.

## The archive

Not wired: no workflow passes `LOZ_ARCHIVE` or the key it needs, so nothing is
archived from Actions. In a run that has them, `LOZ_ARCHIVE=true` writes each edition to the `lozatron` Postgres schema, which
is deliberately not part of the mind/make OS and grants nothing to `anon` or
`authenticated`. An anon key on that project reaches OS tables, so no browser
may ever hold one: any future brief page must read through a server-side route
holding the service key.

The schema must be listed under Settings > API > Exposed schemas. Until it is,
archiving reports `schema_not_exposed` and the brief ships unaffected.

## Required repository secrets

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`
- `GOOGLE_SENDER_EMAIL`
- `LOZ_RECIPIENT_EMAILS`, comma-separated
- `LOZ_CC_EMAILS`, optional comma-separated CC recipients
- `LOZ_OPS_EMAILS`, where previews and cost reports go

Optional:

- `NEWSAPI_KEY`
- `APIFY_TOKEN`
- `ANTHROPIC_API_KEY`, required only when `LOZ_ANALYST` is not `off`
- `OPENAI_API_KEY`, required only when `LOZ_ANALYST_PROVIDER` is `openai`
- `SUPABASE_URL` and `LOZ_SIGNAL_READ_KEY`, required by `learn.yml`
- `SUPABASE_SERVICE_ROLE_KEY`, used by the archive, and by the learning loop when the reader token is absent. No workflow passes it. Never add it to this public repository
- The server path's secrets are listed in [docs/KEYS.md](docs/KEYS.md)

## Paid sources and cost control

The code defaults to off; `briefings.yml` turns paid sources on unless
`LOZ_ENABLE_PAID_SOURCES` is set to `false`. They are gated four ways when on.

**When money may be spent.** At most one paid opportunity a day, on the morning
brief. The profiles no longer serve one purpose, so one answer cannot cover
both. The *social* profiles supply the commentary layer, so they skip the
free-pool test entirely: their job is to say what is being discussed around the
stories we already have, which is most useful on the days there are stories --
exactly the days the old gate skipped them. The *story* profiles keep the
original bargain and run only when the free feeds came up short
(`LOZ_PAID_MIN_FREE`, default 10; it moved up from 6 because widening the free
list raises the count that suppresses them, so otherwise every feed added
quietly retires the paid layer).

Paid scraping previously fired on every non-dry run with no mode check, so the
sixteen breaking checks a day could consume the whole budget overnight, before
the 9am brief that is actually read.

**How much may be spent.** Three independent fail-closed gates: runs per profile
per day, `LOZ_APIFY_DAILY_USD_CAP` (default 1.00) and
`LOZ_APIFY_MONTHLY_USD_CAP` (default 8.00). Above those, every run carries
`maxTotalChargeUsd` and `maxItems`, which Apify enforces on its own side. The
local ledger can only decide whether to start a run; it can never decide how
much that run bills, so the hard ceiling is the one that holds when an actor
misbehaves.

**What it actually cost.** Spend is reserved before dispatch, then reconciled
against the `usageTotalUsd` Apify reports for that run. The estimates in
`PROFILES` are reservations only and have never been an invoice. A failed run
still counts: it still billed.

**Weekly report.** `.github/workflows/apify-cost.yml` emails last week's spend
every Monday at 08:00 ET, to `LOZ_OPS_EMAILS` (falling back to `LOZ_CC_EMAILS`)
and never to the brief's recipients. It reports Lozatron's own runs, not
account-wide Apify usage, which would sweep in unrelated actors and make the
figure unattributable. Run it on demand with
`lozatron --cost-report --dry-run`.

No secret value belongs in this repository, logs, issues or workflow inputs.

## Local verification

```bash
python -m pip install -e . pytest
pytest -q
lozatron --mode briefing --dry-run
```

The September move to GitHub Actions is recorded in
[docs/MIGRATION.md](docs/MIGRATION.md) and
[docs/VPS-RETIREMENT-2026-09-20.md](docs/VPS-RETIREMENT-2026-09-20.md). Both are
history: delivery went back to the server in October.

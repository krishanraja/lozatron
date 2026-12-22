from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path

from . import analyst, costs, gmail, render as render_mod, schedule, store, yields
from .apify import (
    DEFAULT_DAILY_CAP_USD, DEFAULT_MONTHLY_CAP_USD, PROFILE_TIERS, collect_paid,
)
from .brief import compose
from .cluster import attach_commentary, find_patterns, select_analysis, select_clusters
from .core import (
    DeliveryState, candidate, eligible, env_flag, env_float, env_int, env_text,
    passes_hard_gates, render_email, select_stories, utcnow,
)
from .sources import analysis_stories, collect


def edition_id(mode: str, slot: str | None, now: dt.datetime) -> str:
    """Stable identity for one edition, used for the Gmail Message-ID.

    Slot-based when a slot is known, so a retry of the same slot resolves to the
    same message and cannot duplicate. Timestamped otherwise.
    """
    return f"{slot}-{mode}" if slot else f"{now:%Y-%m-%dT%H%M%S}Z-{mode}"


def paid_sources_due(
    mode: str,
    slot: str | None,
    free_candidates: int,
    *,
    dry_run: bool,
) -> tuple[tuple[str, ...], str]:
    """Which paid profiles to run. Returns (profiles, reason).

    Paid scraping used to fire on every non-dry run, with no mode check, which
    meant all sixteen breaking-news checks a day could spend the budget. Those
    run overnight, so the per-profile daily caps were routinely consumed by a
    4am alert before the 9am brief -- the one that is actually read -- ever
    started. Full price, worst possible delivery.

    So: one paid opportunity per day, on the morning brief, and only when the
    free sources came up short. Everything else is free.
    """
    if not env_flag("LOZ_ENABLE_PAID_SOURCES"):
        return (), "disabled"
    if dry_run:
        return (), "dry_run"
    if mode != "briefing":
        return (), "breaking_mode"
    morning = str(min(schedule.parse_slots(env_text("LOZ_BRIEF_SLOTS_ET"))))
    if slot and not slot.endswith(f"T{int(morning):02d}"):
        return (), "not_morning_slot"

    # The social profiles are not a substitute for a thin news pool, so the
    # thinness test does not apply to them. Their job is to say what is being
    # discussed around the stories we already have, which is most useful on
    # the days there are stories -- exactly the days the old gate skipped
    # them. At $0.007 a run the X scraper is roughly 21 cents a month.
    due = tuple(name for name, tier in PROFILE_TIERS.items() if tier == "social")

    # Story-supplying profiles keep the original bargain: pay only when the
    # free feeds came up short. Widening the free list raises this count, so
    # the threshold moved with it -- otherwise every feed added quietly
    # retires the paid layer.
    threshold = env_int("LOZ_PAID_MIN_FREE", 10)
    if free_candidates < threshold:
        due += tuple(name for name, tier in PROFILE_TIERS.items() if tier != "social")
        return due, "due"
    return due, "social_only"


def run(
    mode: str,
    state_path: Path,
    spend_path: Path,
    dry_run: bool,
    *,
    slot_gate: bool = False,
    manual: bool = False,
) -> dict[str, object]:
    """Render and, unless dry_run, deliver one brief.

    `manual` says a person dispatched this run, which only raises the daily
    send ceiling. It defaults to False so a scheduled or clock-triggered run
    keeps the automated ceiling without having to pass anything.
    """
    now = utcnow()
    state = DeliveryState(state_path).load()

    # Briefings are promised at fixed Eastern times, but GitHub's scheduler
    # delivers late and sometimes not at all. The gate asks which slot is
    # outstanding rather than what hour it is now, so a delayed run still
    # delivers and a delivered slot never fires twice.
    slot: str | None = None
    if slot_gate:
        slot = schedule.due_slot(
            now,
            state.delivered_slots(),
            slots=schedule.parse_slots(env_text("LOZ_BRIEF_SLOTS_ET")),
        )
        if slot is None:
            missed = schedule.missed_slot(
                now,
                state.delivered_slots(),
                slots=schedule.parse_slots(env_text("LOZ_BRIEF_SLOTS_ET")),
            )
            return {
                "mode": mode,
                "dry_run": dry_run,
                "skipped": "missed" if missed else "not_due",
                "missed_slot": missed,
                "sent": False,
                "stories_selected": 0,
                "sources_seen": 0,
                "source_errors": [],
                "selected": [],
            }

    stories, source_errors = collect(now)
    window = 8 if mode == "breaking" else 48
    limit = 3 if mode == "breaking" else 10

    # The mechanics pool is fetched and carried separately end to end. It has
    # its own seven-day window, so merging it into `stories` would let essays
    # outnumber the news on any quiet day -- and rule 2 says the answer to a
    # quiet day is a short brief, not a padded one.
    mechanics: list = []
    if mode == "briefing":
        analysis_pool, analysis_errors = analysis_stories(now)
        source_errors.extend(analysis_errors)
        mechanics = select_analysis(analysis_pool, state.contains, now=now)

    # Count what the free sources produced before deciding to pay for more.
    free_candidates = sum(1 for item in stories if candidate(item, now, window))
    paid_changed = False
    run_paid, paid_reason = paid_sources_due(mode, slot, free_candidates, dry_run=dry_run)
    if run_paid:
        paid_stories, paid_errors, paid_changed = collect_paid(spend_path, now, run_paid)
        stories.extend(paid_stories)
        source_errors.extend(paid_errors)

    # Per-source yield. Until this existed, the only way to answer "is this
    # feed earning its place" was for a human to re-run the measurements by
    # hand, which is how Kajabi sat in the list contributing nothing and how
    # a leading-newline ParseError hid a live feed. Counts only -- no titles,
    # no URLs -- so it is safe in a public repo.
    source_yield: dict[str, dict[str, int]] = {}
    for item in stories:
        row = source_yield.setdefault(item.source, {"items": 0, "fresh": 0, "eligible": 0, "delivered": 0})
        row["items"] += 1
        if passes_hard_gates(item, now, window):
            row["fresh"] += 1
        if eligible(item, now, window):
            row["eligible"] += 1

    # Counted for the "screened and set aside" line, which answers the standing
    # complaint that rejections were never explained.
    filtered = {
        "stale": sum(1 for item in stories if not passes_hard_gates(item, now, window)),
        "off-mandate": sum(
            1 for item in stories
            if passes_hard_gates(item, now, window) and not candidate(item, now, window)
        ),
    }
    # What Lauren has already been told, so novelty is judged against her
    # actual history rather than guessed. Empty until the archive is live,
    # which weakens novelty scoring without breaking anything.
    recent = store.recent() if store.configured() else []

    # Clustering collapses one event reported by several outlets into a single
    # entry. `to_mark` carries every member, so outlet B's copy is suppressed
    # the moment outlet A's ships -- which is how the cross-outlet duplicate
    # closes without introducing a second dedup concept.
    # off | shadow | live. Shadow calls the model, validates and logs the
    # result, and still ships the deterministic brief, so its output can be read
    # before Lauren ever sees it.
    analyst_mode = env_text("LOZ_ANALYST", "off").lower()

    # Selection is clustered, corroborated and capped unconditionally. It used
    # to sit behind LOZ_CLUSTERING, which was set on one of the two workflows;
    # the other kept running the ungated path and mailed Lauren uncorroborated
    # Reddit posts. A rule whose job is preventing bad mail must not be
    # switchable by a missing environment variable, so there is no longer a
    # variable and no longer an alternative path.
    #
    # `to_mark` carries every cluster member, so outlet B's copy is suppressed
    # the moment outlet A's ships -- the cross-outlet duplicate closes without
    # a second dedup concept.
    clustering = True
    clusters = select_clusters(
        stories, state.contains, now=now, window_hours=window, limit=limit
    )
    selected = [cluster.leader for cluster in clusters]
    to_mark = [member for cluster in clusters for member in cluster.members]
    corroboration = {cluster.leader.key: cluster.corroboration for cluster in clusters}
    # Mechanics items are marked as delivered so they are not repeated, but
    # they never enter `selected` -- they are not stories and do not count
    # toward the limit or the empty-brief check.
    to_mark += [member for cluster in mechanics for member in cluster.members]

    # Social reaches the brief only in aggregate. It attaches to a story as a
    # count, or becomes one line when several distinct accounts converge on a
    # theme with nothing reported behind it. Never as an entry, never quoted.
    for cluster in clusters:
        row = source_yield.get(cluster.leader.source)
        if row is not None:
            row["delivered"] += 1

    social = [item for item in stories if item.tier == "social"]
    commentary = attach_commentary(clusters, social)
    patterns = [
        f"{len(item.accounts)} accounts discussing {item.label}"
        for item in find_patterns(social, commentary)
    ]

    # Resolved before the analyst, because the feedback buttons in the
    # rendered brief carry it. It used to be assigned after rendering, which
    # was fine until compose needed it and then raised UnboundLocalError on
    # the live-analyst path -- a path no local run reaches without an API key.
    edition = edition_id(mode, slot, now)

    # The analyst scores and explains within the gated set. It never adds a
    # story, never reorders, and never decides how many ship.
    analysis, analysis_reason = (None, "off")
    document = None
    archive_reason = "not_attempted"
    # Mechanics items go to the analyst alongside the news, so they arrive
    # explained rather than as a bare headline and a feed blurb.
    if analyst_mode != "off" and (clusters or mechanics):
        ledger = analyst.LlmLedger(spend_path.parent / "llm_spend.json").load()
        analysis, analysis_reason = analyst.analyse(
            clusters + mechanics, recent,
            ledger=ledger,
            cap_usd=env_float("LOZ_LLM_DAILY_USD_CAP", 2.00),
            monthly_cap_usd=env_float("LOZ_LLM_MONTHLY_USD_CAP", 40.00),
        )

    if analyst_mode == "live" and analysis is not None:
        document = compose(
            clusters, analysis, mode=mode, slot=slot, now=now,
            degraded="" if analysis_reason in ("ok", "partial_analysis") else analysis_reason,
            filtered=filtered, edition_id=edition,
            mechanics=mechanics, commentary=commentary, patterns=patterns,
        )
        # A story the analyst did not reach is thinner than her depth rule
        # allows, and shipping it beside analysed ones is the padding rule 2
        # forbids. Dropped, counted, and the fingerprint is left unmarked so
        # it can come back tomorrow with analysis.
        thin = document.drop_thin_entries()
        if thin:
            thin_keys = {entry.cluster_key for entry in thin}
            selected = [cluster.leader for cluster in clusters
                        if cluster.key not in thin_keys]
            to_mark = [member for cluster in clusters
                       if cluster.key not in thin_keys
                       for member in cluster.members]
            to_mark += [member for cluster in mechanics for member in cluster.members]
            filtered["unanalysed"] = len(thin)
            print(f"::notice title=Dropped unanalysed::{len(thin)} story(ies) "
                  f"had no analysis and were held back rather than sent thin.")
        try:
            subject, text_body, html_body = render_mod.render(document)
        except ValueError:
            # The shape check failed. Fall all the way back rather than send
            # something whose structure we could not verify.
            analysis_reason = "render_shape_failed"
            subject, text_body, html_body = render_email(mode, selected, now)
    else:
        subject, text_body, html_body = render_email(mode, selected, now)
    sent = False
    message_id = ""
    # A briefing with nothing in it used to still send "No qualifying new
    # stories were found", which is three guaranteed emails a day regardless
    # of signal. Silence is the more useful message: a missing brief then
    # means something is wrong rather than nothing happened.
    should_send = bool(selected)
    # Fail-closed daily ceiling. It bounds every send path at once, so no
    # future gate, flag or workflow can produce a flood whatever else is
    # misconfigured. A manual dispatch gets one more than an automated one and
    # is still bounded; see DeliveryState.MAX_MANUAL_SENDS_PER_DAY.
    ceiling_hit = should_send and not state.permits_send(now, manual=manual)
    if ceiling_hit:
        should_send = False
        print(
            "::warning title=Daily email ceiling reached::"
            f"{state.sends_today(now)} brief(s) already sent today, "
            f"ceiling {state.send_ceiling(manual=manual)}; suppressing."
        )
    if should_send and not dry_run:
        message_id = gmail.send(subject, text_body, html_body, edition_id=edition)
        sent = True
        state.mark(to_mark, now)
        if slot:
            state.record_slot(slot, now)
        state.prune(now)
        state.save()
        # Recorded only on a real send, alongside the delivery ledger, so the
        # yield figures describe editions Lauren actually received rather than
        # every dry run and preview.
        ledger = yields.YieldLedger(state_path.parent / "source_yield.json").load()
        ledger.record(source_yield, now)
        ledger.prune(now)
        ledger.save()
        if document is not None:
            archive_reason = store.record(
                document, edition_id=edition, sent=True,
                model=analysis.model if analysis else "",
            )

    result = {
        "mode": mode,
        "slot": slot,
        "clustering": clustering,
        "corroboration": corroboration,
        "analyst_mode": analyst_mode,
        "analysis": analysis_reason,
        "archive": archive_reason,
        "filtered": filtered,
        "edition_id": edition,
        "dry_run": dry_run,
        "sources_seen": len(stories),
        "stories_selected": len(selected),
        "mechanics_selected": len(mechanics),
        "source_yield": source_yield,
        "commentary_attached": sum(len(v) for v in commentary.values()),
        "patterns": patterns,
        "sent": sent,
        "ceiling_hit": ceiling_hit,
        "sends_today": state.sends_today(now),
        "reader_delivery": gmail.reader_delivery_enabled(),
        "message_id_present": bool(message_id),
        "source_errors": source_errors,
        "paid_state_changed": paid_changed,
        "paid_sources": paid_reason,
        "paid_profiles": list(run_paid),
        "free_candidates": free_candidates,
        "selected": [item.to_dict() for item in selected],
    }
    return result


def compare(mode: str, state_path: Path) -> dict[str, object]:
    """Show what clustering would change, against the same collected input.

    Read-only: collects once, runs both selection paths over that identical
    input, and reports the difference. Nothing is sent, nothing is marked.
    """
    now = utcnow()
    state = DeliveryState(state_path).load()
    stories, source_errors = collect(now)
    window = 8 if mode == "breaking" else 48
    limit = 3 if mode == "breaking" else 10

    # The mechanics pool is fetched and carried separately end to end. It has
    # its own seven-day window, so merging it into `stories` would let essays
    # outnumber the news on any quiet day -- and rule 2 says the answer to a
    # quiet day is a short brief, not a padded one.
    mechanics: list = []
    if mode == "briefing":
        analysis_pool, analysis_errors = analysis_stories(now)
        source_errors.extend(analysis_errors)
        mechanics = select_analysis(analysis_pool, state.contains, now=now)

    # Per-source yield. Until this existed, the only way to answer "is this
    # feed earning its place" was for a human to re-run the measurements by
    # hand, which is how Kajabi sat in the list contributing nothing and how
    # a leading-newline ParseError hid a live feed. Counts only -- no titles,
    # no URLs -- so it is safe in a public repo.
    source_yield: dict[str, dict[str, int]] = {}
    for item in stories:
        row = source_yield.setdefault(item.source, {"items": 0, "fresh": 0, "eligible": 0, "delivered": 0})
        row["items"] += 1
        if passes_hard_gates(item, now, window):
            row["fresh"] += 1
        if eligible(item, now, window):
            row["eligible"] += 1

    # Counted for the "screened and set aside" line, which answers the standing
    # complaint that rejections were never explained.
    filtered = {
        "stale": sum(1 for item in stories if not passes_hard_gates(item, now, window)),
        "off-mandate": sum(
            1 for item in stories
            if passes_hard_gates(item, now, window) and not candidate(item, now, window)
        ),
    }
    # What Lauren has already been told, so novelty is judged against her
    # actual history rather than guessed. Empty until the archive is live,
    # which weakens novelty scoring without breaking anything.
    recent = store.recent() if store.configured() else []

    flat = select_stories(stories, state.keys(), now=now, window_hours=window, limit=limit)
    clusters = select_clusters(stories, state.contains, now=now, window_hours=window, limit=limit)

    merged = [
        {
            "title": cluster.leader.title,
            "outlets": cluster.outlets,
            "corroboration": cluster.corroboration,
            "members": [member.title for member in cluster.members],
        }
        for cluster in clusters
        if cluster.corroboration > 1
    ]
    flat_titles = [item.title for item in flat]
    cluster_titles = [cluster.leader.title for cluster in clusters]
    return {
        "mode": mode,
        "sources_seen": len(stories),
        "source_errors": source_errors,
        "unclustered_count": len(flat),
        "clustered_count": len(clusters),
        "merged_events": merged,
        "only_in_unclustered": [t for t in flat_titles if t not in cluster_titles],
        "only_in_clustered": [t for t in cluster_titles if t not in flat_titles],
    }


def learn(profile_path: Path, *, days: int = 30) -> dict[str, object]:
    """Fold Lauren's button feedback into the committed ranking profile.

    Sends nothing and reads no sources. It is deliberately a separate entry
    point from `run`: a brief must never fail because the learning loop could
    not reach Supabase, and a learning run must never be able to send an
    email. Keeping them apart is what makes that true by construction rather
    than by care.

    Writes the profile only when something actually changed, so a quiet week
    leaves no commit and the git history stays a record of real movement.
    """
    from . import profile as profile_mod

    now = utcnow()
    # A failed read leaves the profile alone and is reported by name. This
    # function never raises, because learning must never break delivery; `main`
    # turns a non-empty `read_error` into a failed run, because a green run
    # that read nothing looks exactly like a quiet week.
    read_error = ""
    missing_credentials = False
    try:
        signals = store.signals(days=days)
    except store.MissingCredentials as exc:
        # Distinct from a transient failure, and deliberately loud. Without
        # credentials the loop reads nothing and looks exactly like a quiet
        # week, so it would appear to work for weeks while learning nothing.
        signals = []
        missing_credentials = True
        read_error = str(exc)
    except store.SignalReadError as exc:
        signals = []
        read_error = f"SignalReadError: {exc}"
    except Exception as exc:  # noqa: BLE001
        signals = []
        read_error = f"{type(exc).__name__}"
    learned = profile_mod.Profile(profile_path).load()
    report = learned.learn(signals, now=now)
    changed = bool(report.get("changed"))
    if changed:
        learned.save()
    return {
        "profile": str(profile_path),
        "window_days": days,
        "wrote_profile": changed,
        "weights_now": len(learned.weights),
        "read_error": read_error,
        "missing_credentials": missing_credentials,
        **report,
    }


def preview(mode: str, state_path: Path) -> dict[str, object]:
    """Render a real brief and send it to the ops address only.

    Deliberately separate from `run`: it never reads or writes the delivery
    ledger and never resolves the brief's recipients, so a preview cannot reach
    Lauren and cannot mark a story as delivered. Marking would suppress those
    stories from her next real brief, which is the quiet way a preview does
    damage.
    """
    now = utcnow()
    state = DeliveryState(state_path).load()
    stories, source_errors = collect(now)
    window = 8 if mode == "breaking" else 48
    limit = 3 if mode == "breaking" else 10

    # The mechanics pool is fetched and carried separately end to end. It has
    # its own seven-day window, so merging it into `stories` would let essays
    # outnumber the news on any quiet day -- and rule 2 says the answer to a
    # quiet day is a short brief, not a padded one.
    mechanics: list = []
    if mode == "briefing":
        analysis_pool, analysis_errors = analysis_stories(now)
        source_errors.extend(analysis_errors)
        mechanics = select_analysis(analysis_pool, state.contains, now=now)

    # Show what she would actually receive, so already-delivered stories are
    # still suppressed here.
    clusters = select_clusters(stories, state.contains, now=now, window_hours=window, limit=limit)

    analysis, reason = (None, "off")
    if env_text("LOZ_ANALYST", "off").lower() != "off" and (clusters or mechanics):
        ledger = analyst.LlmLedger(state_path.parent / "llm_spend.json").load()
        analysis, reason = analyst.analyse(
            clusters + mechanics, [], ledger=ledger,
            cap_usd=env_float("LOZ_LLM_DAILY_USD_CAP", 2.00),
            monthly_cap_usd=env_float("LOZ_LLM_MONTHLY_USD_CAP", 40.00),
        )

    filtered = {
        "stale": sum(1 for item in stories if not passes_hard_gates(item, now, window)),
        "off-mandate": sum(
            1 for item in stories
            if passes_hard_gates(item, now, window) and not candidate(item, now, window)
        ),
    }
    document = compose(
        clusters, analysis, mode=mode, slot=None, now=now,
        degraded="" if reason in ("ok", "partial_analysis", "off") else reason,
        filtered=filtered,
        edition_id=edition_id(mode, None, now),
        mechanics=mechanics,
    )
    subject, text_body, html_body = render_mod.render(document)
    subject = f"[PREVIEW] {subject}"

    to = gmail.ops_recipients()
    # Fails the run rather than sending if ops resolves to the reader. See
    # gmail.assert_not_reader: Krish approves every test before Lauren sees
    # one, and that rule needs a mechanism, not a memory.
    gmail.assert_not_reader(to, "preview recipients")
    sent = False
    if to:
        gmail.send(subject, text_body, html_body, to=to, cc=[])
        sent = True
    return {
        "mode": mode,
        "preview": True,
        "sources_seen": len(stories),
        "stories": len(clusters),
        "mechanics": len(mechanics),
        "analysis": reason,
        "analyst_model": analysis.model if analysis else "",
        "sent": sent,
        "recipients": len(to),
        "source_errors": source_errors,
        "titles": [cluster.leader.title for cluster in clusters],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Lozatron email briefings")
    parser.add_argument("--mode", choices=("briefing", "breaking"), default="briefing")
    parser.add_argument("--state", type=Path, default=Path("state/delivered.json"))
    parser.add_argument("--spend-state", type=Path, default=Path("state/spend.json"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verify-credentials", action="store_true")
    parser.add_argument("--no-slot-gate", action="store_true",
                        help="Deliver regardless of the Eastern slot ledger")
    parser.add_argument("--preview", action="store_true",
                        help="Render a real brief and send it to the ops address only")
    parser.add_argument("--cost-report", action="store_true",
                        help="Email the weekly Apify spend report to the ops address")
    parser.add_argument("--compare", action="store_true",
                        help="Print clustered vs unclustered selection; sends nothing")
    parser.add_argument("--learn", action="store_true",
                        help="Fold Lauren's button feedback into state/profile.json")
    parser.add_argument("--profile", type=Path, default=Path("state/profile.json"))
    parser.add_argument("--signal-days", type=int, default=30)
    args = parser.parse_args()

    if args.verify_credentials:
        gmail.verify_credentials()
        print(json.dumps({"credentials_valid": True}))
        return 0

    if args.cost_report:
        report = costs.gather(args.spend_state, utcnow(),
                              yield_path=args.state.parent / "source_yield.json")
        caps = {
            "daily": env_float("LOZ_APIFY_DAILY_USD_CAP", DEFAULT_DAILY_CAP_USD),
            "monthly": env_float("LOZ_APIFY_MONTHLY_USD_CAP", DEFAULT_MONTHLY_CAP_USD),
        }
        subject, text_body, html_body = costs.render(report, caps=caps)
        to = gmail.ops_recipients()
        sent = False
        if to and not args.dry_run:
            gmail.send(subject, text_body, html_body, to=to, cc=[])
            sent = True
        print(json.dumps({**report, "sent": sent, "recipients": len(to)}, indent=2, default=str))
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as handle:
                handle.write(
                    f"## Lozatron Apify cost\n\n"
                    f"- Week: {report['start']} to {report['end']}\n"
                    + (
                        f"- Total: ${report['total']:.2f} across {report['runs']} runs\n"
                        if report["measured"]
                        else f"- Total: not measured. {costs.NOT_MEASURED}\n"
                    ) +
                    f"- Month to date, recorded runs only: ${report['month_to_date']:.2f}\n"
                    f"- Emailed: {sent}\n"
                )
        if not to:
            print("::warning title=No ops recipients::Set LOZ_OPS_EMAILS or LOZ_CC_EMAILS.")
        return 0

    if args.preview:
        result = preview(args.mode, args.state)
        print(json.dumps(result, indent=2, default=str))
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as handle:
                handle.write(
                    f"## Lozatron preview ({args.mode})\n\n"
                    f"- Stories: {result['stories']}\n"
                    f"- Analyst: {result['analysis']} {result['analyst_model']}\n"
                    f"- Sent to ops: {result['sent']} ({result['recipients']} recipient(s))\n"
                )
        if not result["recipients"]:
            print("::warning title=No ops recipients::Set LOZ_OPS_EMAILS or LOZ_CC_EMAILS.")
        return 0

    if args.compare:
        print(json.dumps(compare(args.mode, args.state), indent=2, default=str))
        return 0

    if args.learn:
        result = learn(args.profile, days=args.signal_days)
        output = json.dumps(result, indent=2, default=str)
        print(output)
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as handle:
                handle.write(f"## Lozatron learning\n\n```json\n{output}\n```\n")
        if result.get("missing_credentials"):
            # Fail the run. This workflow sends no email and gates no brief,
            # so a red tick here costs nothing and is the only thing that
            # distinguishes "not wired up" from "a quiet week".
            print(
                "::error title=Learning loop has no credentials::"
                "SUPABASE_URL and LOZ_SIGNAL_READ_KEY are not both set, so "
                "Lauren's feedback cannot be read and the profile will never "
                "change. Add both as repository secrets, using the read-only "
                "token from scripts/mint_reader_token.py. Never add the "
                "service key here: this repository is public."
            )
            return 1
        if result.get("read_error"):
            print(
                "::error title=Feedback could not be read::"
                f"{result['read_error']}. Nothing was learned and the profile "
                "is unchanged. This is not a quiet week: check the reader "
                "token and the Supabase project."
            )
            return 1
        return 0

    # Scheduled briefings go through the slot gate; a manual dispatch always
    # runs, so a human can force a delivery without fighting the ledger. The
    # VPS clock dispatches with LOZ_TRIGGER=clock: it stands in for the
    # schedule, so it is gated exactly like one, and a clock run and a late
    # hourly knock can never both send the same slot.
    slot_gate = (
        args.mode == "briefing"
        and (
            os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            or os.environ.get("LOZ_TRIGGER") == "clock"
        )
        and not args.no_slot_gate
    )
    # A person dispatched this if GitHub says it was a workflow_dispatch and
    # the trigger input is not the VPS clock. The clock stands in for the
    # schedule, so it must not inherit a human's higher send ceiling -- that
    # would hand an automated path the one exemption meant for a person.
    manual = (
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("LOZ_TRIGGER") not in ("clock", "schedule")
    )
    result = run(
        args.mode, args.state, args.spend_state, args.dry_run,
        slot_gate=slot_gate, manual=manual,
    )
    output = json.dumps(result, indent=2, default=str)
    print(output)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            lines = [f"## Lozatron {args.mode}", ""]
            if result.get("skipped") == "missed":
                lines.append(f"- MISSED: slot {result['missed_slot']} closed with nothing delivered")
            elif result.get("skipped"):
                lines.append(f"- Skipped: {result['skipped']} (no Eastern slot outstanding)")
            else:
                lines += [
                    f"- Slot: {result.get('slot') or 'n/a'}",
                    f"- Sources seen: {result['sources_seen']}",
                    f"- Stories selected: {result['stories_selected']}",
                    f"- Email sent: {result['sent']}",
                    f"- Analyst: {result.get('analyst_mode')} ({result.get('analysis')})",
                    f"- Paid sources: {result.get('paid_sources')}",
                    f"- Source errors: {len(result['source_errors'])}",
                ]
            handle.write("\n".join(lines) + "\n")
    if result.get("skipped") == "missed":
        # A green run that sent nothing is how three days of silence went
        # unnoticed. Fail, so GitHub's own failure email says so.
        print(f"::error title=BRIEF MISSED::Slot {result['missed_slot']} closed "
              "with nothing delivered. Dispatch the workflow with dry_run=false to send it.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Report per-invocation token usage and account quota snapshots for Codex CLI sessions.

Reads Codex CLI rollout JSONL logs under $CODEX_HOME/sessions (default: ~/.codex/sessions).
Supports single or multiple session IDs belonging to one task, detects concurrent Codex
sessions overlapping in time, and prints a Markdown report or JSON summary.

Usage:
  python3 codex-usage.py <session_id> [<session_id> ...]
  python3 codex-usage.py <session_id>:2-3 --json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

TOKEN_KEYS = (
    "input_tokens",
    "cached_input_tokens",
    "cache_write_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)

CST = timezone(timedelta(hours=8))


@dataclass
class QuotaPoint:
    used_percent: float | None
    window_minutes: int | None
    resets_at: int | None


@dataclass
class TurnUsage:
    session_id: str
    turn_index: int
    start_ts: datetime | None
    end_ts: datetime | None
    tokens: dict[str, int]
    primary_start: QuotaPoint | None
    primary_end: QuotaPoint | None
    secondary_start: QuotaPoint | None
    secondary_end: QuotaPoint | None
    plan_type: str | None
    concurrent_sessions: list[str]


def parse_ts(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def fmt_ts_short(dt: datetime | None) -> str:
    if dt is None:
        return "-"
    return dt.astimezone(CST).strftime("%H:%M:%S")


def fmt_reset(epoch: int | None) -> str:
    if epoch is None:
        return "-"
    return datetime.fromtimestamp(epoch, tz=CST).strftime("%m-%d %H:%M CST")


def fmt_int(n: int) -> str:
    return f"{n:,}"


def extract_quota(rl: dict[str, Any] | None, key: str) -> QuotaPoint | None:
    if not isinstance(rl, dict):
        return None
    slot = rl.get(key)
    if not isinstance(slot, dict):
        return None
    used = slot.get("used_percent")
    return QuotaPoint(
        used_percent=float(used) if isinstance(used, (int, float)) else None,
        window_minutes=slot.get("window_minutes"),
        resets_at=slot.get("resets_at"),
    )


def find_session_file(sessions_root: Path, session_id: str) -> Path | None:
    if not sessions_root.is_dir():
        return None
    matches = sorted(sessions_root.rglob(f"*{session_id}*.jsonl"))
    if not matches:
        return None
    # Prefer exact suffix match on session_id
    for m in reversed(matches):
        if m.stem.endswith(session_id):
            return m
    return matches[-1]


def parse_session_turns(jsonl_path: Path, fallback_sid: str) -> tuple[str, list[TurnUsage]]:
    session_id = fallback_sid
    raw_turns: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def start_turn(ts: datetime | None) -> dict[str, Any]:
        return {
            "start_ts": ts,
            "end_ts": ts,
            "first_rl": None,
            "last_rl": None,
            "last_total": None,
            "plan_type": None,
            "has_tokens": False,
        }

    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            ts = parse_ts(obj.get("timestamp"))
            ev_type = obj.get("type")
            payload = obj.get("payload")
            if not isinstance(payload, dict):
                continue

            if ev_type == "session_meta":
                sid = payload.get("id") or payload.get("session_id")
                if isinstance(sid, str) and sid:
                    session_id = sid
                continue

            pt = payload.get("type")
            if pt == "task_started":
                if current is not None:
                    raw_turns.append(current)
                current = start_turn(ts)
                continue

            if pt in ("task_complete", "turn_aborted"):
                if current is not None:
                    if ts is not None:
                        current["end_ts"] = ts
                    raw_turns.append(current)
                    current = None
                continue

            if pt == "token_count":
                if current is None:
                    current = start_turn(ts)
                if ts is not None:
                    if current["start_ts"] is None:
                        current["start_ts"] = ts
                    current["end_ts"] = ts

                info = payload.get("info")
                if isinstance(info, dict):
                    tot = info.get("total_token_usage")
                    if isinstance(tot, dict):
                        current["last_total"] = {
                            k: int(tot.get(k) or 0) for k in TOKEN_KEYS
                        }
                        current["has_tokens"] = True

                rl = payload.get("rate_limits")
                if isinstance(rl, dict):
                    if current["first_rl"] is None:
                        current["first_rl"] = rl
                    current["last_rl"] = rl
                    if rl.get("plan_type"):
                        current["plan_type"] = str(rl["plan_type"])

    if current is not None:
        raw_turns.append(current)

    prev_total = {k: 0 for k in TOKEN_KEYS}
    turns: list[TurnUsage] = []
    for idx, t in enumerate(raw_turns, start=1):
        if t["last_total"] is not None:
            delta = {
                k: max(0, t["last_total"][k] - prev_total[k]) for k in TOKEN_KEYS
            }
            prev_total = t["last_total"]
        else:
            delta = {k: 0 for k in TOKEN_KEYS}

        turns.append(
            TurnUsage(
                session_id=session_id,
                turn_index=idx,
                start_ts=t["start_ts"],
                end_ts=t["end_ts"],
                tokens=delta,
                primary_start=extract_quota(t["first_rl"], "primary"),
                primary_end=extract_quota(t["last_rl"], "primary"),
                secondary_start=extract_quota(t["first_rl"], "secondary"),
                secondary_end=extract_quota(t["last_rl"], "secondary"),
                plan_type=t["plan_type"],
                concurrent_sessions=[],
            )
        )

    return session_id, turns


def parse_turn_selector(spec: str) -> tuple[str, set[int] | None]:
    if ":" not in spec:
        return spec.strip(), None
    sid, sel = spec.rsplit(":", 1)
    selected: set[int] = set()
    for part in sel.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            selected.update(range(int(lo_s), int(hi_s) + 1))
        else:
            selected.add(int(part))
    return sid.strip(), selected or None


def detect_concurrency(
    sessions_root: Path,
    turns: list[TurnUsage],
    excluded_session_ids: set[str],
) -> None:
    valid_turns = [t for t in turns if t.start_ts and t.end_ts]
    if not valid_turns or not sessions_root.is_dir():
        return

    # Collect date directories covering +-1 day around all target turns
    candidate_dirs: set[Path] = set()
    for t in valid_turns:
        assert t.start_ts is not None and t.end_ts is not None
        for dt in (t.start_ts, t.end_ts):
            for offset in (-1, 0, 1):
                day = (dt.astimezone(CST) + timedelta(days=offset)).date()
                day_dir = sessions_root / f"{day.year:04d}" / f"{day.month:02d}" / f"{day.day:02d}"
                if day_dir.is_dir():
                    candidate_dirs.add(day_dir)
                day_utc = (dt.astimezone(timezone.utc) + timedelta(days=offset)).date()
                day_utc_dir = (
                    sessions_root
                    / f"{day_utc.year:04d}"
                    / f"{day_utc.month:02d}"
                    / f"{day_utc.day:02d}"
                )
                if day_utc_dir.is_dir():
                    candidate_dirs.add(day_utc_dir)

    other_files: list[Path] = []
    for d in sorted(candidate_dirs):
        for p in sorted(d.glob("*.jsonl")):
            if any(sid in p.stem for sid in excluded_session_ids):
                continue
            other_files.append(p)

    for path in other_files:
        other_sid = path.stem.split("-")[-1]
        active_times: list[datetime] = []
        try:
            with path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if '"session_meta"' in line:
                        try:
                            meta = json.loads(line).get("payload", {})
                            sid = meta.get("id") or meta.get("session_id")
                            if isinstance(sid, str) and sid:
                                other_sid = sid
                        except json.JSONDecodeError:
                            pass
                        continue
                    if '"token_count"' not in line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    ts = parse_ts(obj.get("timestamp"))
                    if ts is not None:
                        active_times.append(ts)
        except OSError:
            continue

        if other_sid in excluded_session_ids or not active_times:
            continue

        for t in valid_turns:
            assert t.start_ts is not None and t.end_ts is not None
            if any(t.start_ts <= ts <= t.end_ts for ts in active_times):
                if other_sid not in t.concurrent_sessions:
                    t.concurrent_sessions.append(other_sid)


def format_quota_cell(
    start: QuotaPoint | None,
    end: QuotaPoint | None,
    is_concurrent: bool,
) -> str:
    if end is None or end.used_percent is None:
        return "-"
    end_pct = int(round(end.used_percent))
    if start is None or start.used_percent is None:
        return f"快照 {end_pct}%"

    start_pct = int(round(start.used_percent))
    reset_happened = (
        start.resets_at is not None
        and end.resets_at is not None
        and abs(end.resets_at - start.resets_at) > 600
    ) or (end_pct < start_pct)

    if reset_happened:
        return f"{start_pct}%→{end_pct}%（窗口已重置）"

    delta = end_pct - start_pct
    if is_concurrent:
        return f"{start_pct}%→{end_pct}%（+{delta}% 含并发）"
    return f"{start_pct}%→{end_pct}%（+{delta}%）"


def render_markdown(turns: list[TurnUsage]) -> str:
    lines: list[str] = []
    lines.append("### Codex 配额与 Token 消耗报告")
    lines.append("")
    lines.append(
        "| 调用 | Session | 时段 (CST) | 非缓存输入 | 缓存输入 | 输出 (含推理) | 5h 配额窗口 | 7d 配额窗口 |"
    )
    lines.append(
        "| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |"
    )

    totals = {k: 0 for k in TOKEN_KEYS}
    all_concurrent: set[str] = set()
    latest_primary: QuotaPoint | None = None
    latest_secondary: QuotaPoint | None = None
    latest_end_ts: datetime | None = None
    plan_type: str | None = None

    for seq, t in enumerate(turns, start=1):
        for k in TOKEN_KEYS:
            totals[k] += t.tokens[k]
        all_concurrent.update(t.concurrent_sessions)
        if t.plan_type:
            plan_type = t.plan_type

        uncached = max(0, t.tokens["input_tokens"] - t.tokens["cached_input_tokens"])
        out_str = (
            f"{fmt_int(t.tokens['output_tokens'])} "
            f"(推理 {fmt_int(t.tokens['reasoning_output_tokens'])})"
        )
        time_span = f"{fmt_ts_short(t.start_ts)}–{fmt_ts_short(t.end_ts)}"
        is_conc = bool(t.concurrent_sessions)

        lines.append(
            f"| #{seq} (turn {t.turn_index}) | `{t.session_id[:8]}` | {time_span} | "
            f"{fmt_int(uncached)} | {fmt_int(t.tokens['cached_input_tokens'])} | {out_str} | "
            f"{format_quota_cell(t.primary_start, t.primary_end, is_conc)} | "
            f"{format_quota_cell(t.secondary_start, t.secondary_end, is_conc)} |"
        )

        if t.end_ts is not None and (latest_end_ts is None or t.end_ts >= latest_end_ts):
            latest_end_ts = t.end_ts
            if t.primary_end is not None:
                latest_primary = t.primary_end
            if t.secondary_end is not None:
                latest_secondary = t.secondary_end

    total_uncached = max(0, totals["input_tokens"] - totals["cached_input_tokens"])
    lines.append("")
    lines.append(
        f"- **本轮汇总（共 {len(turns)} 次调用）**："
        f"总计 `{fmt_int(totals['total_tokens'])}` tokens"
        f"（非缓存输入 `{fmt_int(total_uncached)}` / 缓存输入 `{fmt_int(totals['cached_input_tokens'])}` / "
        f"输出 `{fmt_int(totals['output_tokens'])}`，其中推理 `{fmt_int(totals['reasoning_output_tokens'])}`）"
    )

    if latest_primary and latest_primary.used_percent is not None:
        p_pct = int(round(latest_primary.used_percent))
        s_part = ""
        if latest_secondary and latest_secondary.used_percent is not None:
            s_pct = int(round(latest_secondary.used_percent))
            s_part = f"；7d 窗口已用 `{s_pct}%`（重置：{fmt_reset(latest_secondary.resets_at)}）"
        plan_part = f"（计划：`{plan_type}`）" if plan_type else ""
        lines.append(
            f"- **账户当前配额快照{plan_part}**："
            f"5h 窗口已用 `{p_pct}%`（重置：{fmt_reset(latest_primary.resets_at)}）{s_part}"
        )

    if all_concurrent:
        short_ids = ", ".join(f"`{sid[:8]}`" for sid in sorted(all_concurrent))
        lines.append(
            f"- **⚠️ 并发提示**：本轮期间检测到 {len(all_concurrent)} 个其他并发 Codex 会话（{short_ids}）。"
            f"上述 Token 消耗精确归属本任务，但 5h/7d 配额百分比为**账号级共享快照（含并发消耗）**，不可直接视为本任务独占扣减。"
        )
    else:
        lines.append(
            "- **口径说明**：Token 消耗按单次调用精确统计；5h/7d 百分比来自 Codex 服务端 1% 粒度账户快照（起点为该次首请求返回后读数）。"
        )

    return "\n".join(lines)


def to_json_payload(turns: list[TurnUsage]) -> dict[str, Any]:
    return {
        "invocations": [
            {
                "session_id": t.session_id,
                "turn_index": t.turn_index,
                "start_ts": t.start_ts.isoformat() if t.start_ts else None,
                "end_ts": t.end_ts.isoformat() if t.end_ts else None,
                "tokens": t.tokens,
                "primary_start": t.primary_start.__dict__ if t.primary_start else None,
                "primary_end": t.primary_end.__dict__ if t.primary_end else None,
                "secondary_start": t.secondary_start.__dict__ if t.secondary_start else None,
                "secondary_end": t.secondary_end.__dict__ if t.secondary_end else None,
                "concurrent_sessions": t.concurrent_sessions,
            }
            for t in turns
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Summarize per-invocation Codex token usage and 5h/7d quota snapshots."
    )
    parser.add_argument(
        "sessions",
        nargs="+",
        help="One or more Codex session IDs (optionally suffixed with :turn or :start-end, e.g. <id>:2-3)",
    )
    parser.add_argument(
        "--codex-home",
        default=os.environ.get("CODEX_HOME", str(Path.home() / ".codex")),
        help="Path to CODEX_HOME (default: $CODEX_HOME or ~/.codex)",
    )
    parser.add_argument(
        "--no-concurrency-check",
        action="store_true",
        help="Skip scanning other rollout files for concurrent session overlap",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON instead of Markdown",
    )
    args = parser.parse_args()

    sessions_root = Path(args.codex_home).expanduser() / "sessions"
    collected_turns: list[TurnUsage] = []
    target_session_ids: set[str] = set()

    for spec in args.sessions:
        raw_sid, selector = parse_turn_selector(spec)
        jsonl_path = find_session_file(sessions_root, raw_sid)
        if jsonl_path is None:
            print(f"Error: rollout log not found for session '{raw_sid}' under {sessions_root}", file=sys.stderr)
            return 1
        sid, turns = parse_session_turns(jsonl_path, raw_sid)
        target_session_ids.add(sid)
        for t in turns:
            if selector is None or t.turn_index in selector:
                collected_turns.append(t)

    if not collected_turns:
        print("Error: no matching invocations found.", file=sys.stderr)
        return 1

    collected_turns.sort(key=lambda t: (t.start_ts or datetime.min.replace(tzinfo=timezone.utc), t.turn_index))

    if not args.no_concurrency_check:
        detect_concurrency(sessions_root, collected_turns, target_session_ids)

    if args.json:
        print(json.dumps(to_json_payload(collected_turns), ensure_ascii=False, indent=2))
    else:
        print(render_markdown(collected_turns))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

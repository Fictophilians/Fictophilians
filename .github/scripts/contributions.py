#!/usr/bin/env python3
"""Generate contributions.svg: total contributions, current and longest streak.

Reads the public GitHub contribution calendar, so the total matches the number
shown on the profile exactly. Standard library only.
Env vars:
  GH_USER   GitHub username (default: repository owner)
  OUTPUT    output path (default contributions.svg)
"""
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "Fictophilians"
OUTPUT = os.environ.get("OUTPUT", "contributions.svg")
URL = f"https://github.com/users/{USER}/contributions"

W, H = 495, 200
BG, BORDER = "#0D1117", "#30363D"
TITLE, TEXT, MUTED, ACCENT = "#3B82F6", "#C9D1D9", "#8B949E", "#3B82F6"


def fetch() -> str:
    req = urllib.request.Request(URL, headers={"User-Agent": "contributions-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def parse(html):
    """Return (total, {iso_date: count}) parsed from the contribution calendar."""
    total = None
    m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if m:
        total = int(m.group(1).replace(",", ""))

    days = {}
    for cell in html.split("<td"):
        d = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', cell)
        if not d:
            continue
        n = 0
        tip = re.search(r"<tool-tip[^>]*>([^<]*)</tool-tip>", cell)
        if tip:
            num = re.match(r"\s*(\d+)", tip.group(1))
            if num:
                n = int(num.group(1))
        days[d.group(1)] = n
    return total, days


def _as_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def streaks(days):
    """Return (current_len, current_start, longest_len, longest_start, longest_end)."""
    ordered = sorted(days)
    if not ordered:
        return 0, None, 0, None, None

    runs = []  # (length, start, end) for every active run
    start = None
    length = 0
    prev = None
    for day in ordered:
        if days[day] > 0:
            adjacent = prev is not None and _as_date(day) - _as_date(prev) == timedelta(days=1)
            if adjacent and days[prev] > 0:
                length += 1
            else:
                start = day
                length = 1
            runs.append((length, start, day))
        else:
            start = None
            length = 0
        prev = day

    if not runs:
        return 0, None, 0, None, None

    longest = max(runs, key=lambda r: (r[0], r[2]))

    # The last run still counts as current when it ends today or yesterday,
    # since the day in progress may simply have no commits yet.
    last_run = runs[-1]
    gap = (_as_date(ordered[-1]) - _as_date(last_run[2])).days
    if gap <= 1:
        return last_run[0], last_run[1], longest[0], longest[1], longest[2]
    return 0, None, longest[0], longest[1], longest[2]


def fmt_range(start, end):
    if not start:
        return ""
    a = _as_date(start)
    if end and end != start:
        b = _as_date(end)
        if a.year == b.year:
            return f"{a.strftime('%b')} {a.day} - {b.strftime('%b')} {b.day}, {b.year}"
        return f"{a.strftime('%b')} {a.day}, {a.year} - {b.strftime('%b')} {b.day}, {b.year}"
    return f"{a.strftime('%b')} {a.day}, {a.year}"


def render(total, days, cur_len, cur_start, best_len, best_start, best_end):
    col = W / 3
    centers = [col * 0.5, col * 1.5, col * 2.5]
    updated = datetime.now(timezone.utc).strftime("%b %d, %Y %H:%M UTC")

    cells = [
        (f"{total:,}" if total is not None else "-", "TOTAL CONTRIBUTIONS", "Last 365 days"),
        (f"{cur_len}", "CURRENT STREAK", fmt_range(cur_start, None) if cur_len else "No active streak"),
        (f"{best_len}", "LONGEST STREAK", fmt_range(best_start, best_end) if best_len else "-"),
    ]

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="GitHub contributions: {total} total, {cur_len} day streak">',
        "<style>",
        "text{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif}",
        f".v{{font-size:30px;font-weight:700;fill:#FFFFFF}}",
        f".l{{font-size:10.5px;font-weight:600;fill:{TITLE};letter-spacing:1.1px}}",
        f".d{{font-size:11.5px;fill:{MUTED}}}",
        f".f{{font-size:10px;fill:{MUTED}}}",
        "</style>",
        f'<rect width="{W}" height="{H}" rx="6" fill="{BG}"/>',
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="6" fill="none" stroke="{BORDER}"/>',
    ]

    for i, (value, label, desc) in enumerate(cells):
        cx = centers[i]
        out += [
            f'<text class="v" x="{cx}" y="82" text-anchor="middle">{escape(value)}</text>',
            f'<text class="l" x="{cx}" y="107" text-anchor="middle">{escape(label)}</text>',
            f'<text class="d" x="{cx}" y="128" text-anchor="middle">{escape(desc)}</text>',
        ]
        if i:
            x = col * i
            out.append(
                f'<line x1="{x}" y1="34" x2="{x}" y2="146" stroke="{BORDER}" stroke-width="1"/>'
            )

    out += [
        f'<line x1="24" y1="160" x2="{W - 24}" y2="160" stroke="{BORDER}" stroke-width="1"/>',
        f'<text class="f" x="{W / 2}" y="179" text-anchor="middle">@ {USER} · updated {updated}</text>',
        "</svg>",
    ]
    return "\n".join(out) + "\n"


def main():
    html = fetch()
    total, days = parse(html)
    if not days:
        print("No contribution data found; leaving the card unchanged.", file=sys.stderr)
        return 1
    if total is None:
        total = sum(days.values())
    card = render(total, days, *streaks(days))
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(card)
    print(f"Wrote {OUTPUT}: total={total}, days={len(days)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
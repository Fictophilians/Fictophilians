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
import urllib.parse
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


def streaks(days, today=None):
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
    # since the day in progress may simply have no commits yet. The reference
    # is today, not the final calendar cell: the calendar always extends to
    # Saturday of the current week with zero-count future cells, which would
    # otherwise reset the current streak mid-week.
    last_run = runs[-1]
    last_active = _as_date(last_run[2])
    reference = today or datetime.now(timezone.utc).date()
    if last_active > reference:
        reference = last_active
    gap = (reference - last_active).days
    if gap <= 1:
        return last_run[0], last_run[1], longest[0], longest[1], longest[2]
    return 0, None, longest[0], longest[1], longest[2]


def fmt_range(start, end=None, with_year=True):
    if not start:
        return ""
    a = _as_date(start)
    if end and end != start:
        b = _as_date(end)
        if a.year == b.year:
            return f"{a.strftime('%b')} {a.day} - {b.strftime('%b')} {b.day}"
        return f"{a.strftime('%b')} {a.day}, {a.year} - {b.strftime('%b')} {b.day}, {b.year}"
    if with_year:
        return f"{a.strftime('%b')} {a.day}, {a.year}"
    return f"{a.strftime('%b')} {a.day}"


FONT = '"Segoe UI", Ubuntu, sans-serif'
FIRE = (
    "M 1.5 0.67 C 1.5 0.67 2.24 3.32 2.24 5.47 C 2.24 7.53 0.89 9.2 -1.17 9.2 "
    "C -3.23 9.2 -4.79 7.53 -4.79 5.47 L -4.76 5.11 C -6.78 7.51 -8 10.62 -8 13.99 "
    "C -8 18.41 -4.42 22 0 22 C 4.42 22 8 18.41 8 13.99 C 8 8.6 5.41 3.79 1.5 0.67 Z "
    "M -0.29 19 C -2.07 19 -3.51 17.6 -3.51 15.86 C -3.51 14.24 -2.46 13.1 -0.7 12.74 "
    "C 1.07 12.38 2.9 11.53 3.92 10.16 C 4.31 11.45 4.51 12.81 4.51 14.2 "
    "C 4.51 16.85 2.36 19 -0.29 19 Z"
)


def _text(cx, ty, value, size, weight, fill):
    return (
        f'<g transform="translate({cx}, {ty})">'
        f'<text x="0" y="{size + 4}" text-anchor="middle" fill="{fill}" stroke="none" '
        f'font-family=\'{FONT}\' font-weight="{weight}" font-size="{size}px">'
        f"{escape(str(value))}</text></g>"
    )


def render(total, days, cur_len, cur_start, best_len, best_start, best_end):
    """Layout mirrors streak-stats.demolab.com so the card looks like the old one."""
    ordered = sorted(days)
    active = [d for d in ordered if days[d] > 0]
    last_active = active[-1] if active else None
    total_range = f"{fmt_range(ordered[0])} - Present" if ordered else ""
    cur_range = fmt_range(cur_start, last_active) if cur_len else ""
    best_range = fmt_range(best_start, best_end) if best_len else ""
    shown_total = f"{total:,}" if total is not None else "-"

    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
            f'width="{W}px" height="{H}px" role="img" direction="ltr" '
            f'aria-label="GitHub contributions: {shown_total} total, {cur_len} day streak">',
            "<defs>",
            f'<clipPath id="outer_rectangle"><rect width="{W}" height="{H}" rx="4.5"/></clipPath>',
            '<mask id="mask_out_ring_behind_fire">',
            f'<rect width="{W}" height="{H}" fill="white"/>',
            '<ellipse cx="247.5" cy="32" rx="13" ry="18" fill="black"/>',
            "</mask>",
            "</defs>",
            '<g clip-path="url(#outer_rectangle)">',
            f'<rect fill="{BG}" rx="4.5" x="0.5" y="0.5" width="{W - 1}" height="{H - 1}"/>',
            f'<rect fill="none" stroke="{BORDER}" stroke-width="1" rx="4.5" '
            f'x="0.5" y="0.5" width="{W - 1}" height="{H - 1}"/>',
            f'<line x1="165" y1="28" x2="165" y2="170" stroke="{BORDER}" stroke-width="1"/>',
            f'<line x1="330" y1="28" x2="330" y2="170" stroke="{BORDER}" stroke-width="1"/>',
            # total contributions
            _text(82.5, 48, shown_total, 28, 700, "#ffffff"),
            _text(82.5, 84, "Total Contributions", 14, 400, MUTED),
            _text(82.5, 114, total_range, 12, 400, MUTED),
            # current streak
            _text(247.5, 117, "Current Streak", 14, 700, ACCENT),
            _text(247.5, 139, cur_range, 12, 400, MUTED),
            '<g mask="url(#mask_out_ring_behind_fire)">',
            f'<circle cx="247.5" cy="71" r="40" fill="none" stroke="{ACCENT}" stroke-width="5"/>',
            "</g>",
            f'<g transform="translate(247.5, 19.5)" fill="{ACCENT}">',
            f'<path d="{FIRE}"/>',
            "</g>",
            f'<g transform="translate(247.5, 48)"><text x="0" y="32" text-anchor="middle" '
            f'fill="#ffffff" stroke="none" font-family=\'{FONT}\' font-weight="700" '
            f'font-size="28px">{cur_len}</text></g>',
            # longest streak
            _text(412.5, 48, best_len, 28, 700, "#ffffff"),
            _text(412.5, 84, "Longest Streak", 14, 400, MUTED),
            _text(412.5, 114, best_range, 12, 400, MUTED),
            "</g>",
            "</svg>",
        ]
    ) + "\n"


def bump_card_cache(readme_text: str, card_name: str, stamp: str) -> str:
    """Set the ?v= cache-bust query on a card image URL in the README.

    GitHub proxies README images through Camo, which caches by URL, so a
    fresh query forces the newly generated card to be fetched. Only the
    matching card URL is rewritten; other attributes stay untouched.
    """

    def _replace(match):
        url = match.group(0)
        parts = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        query = [(k, v) for k, v in query if k != "v"] + [("v", stamp)]
        return urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), parts.fragment)
        )

    pattern = re.compile(r"https?://[^\s\"')]*" + re.escape(card_name) + r"(?:\?[^\s\"')]*|)")
    return pattern.sub(_replace, readme_text)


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
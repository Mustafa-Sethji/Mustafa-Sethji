"""Render the public calendar. Requires only Python 3.10+ and GitHub."""
import argparse
import re
from datetime import date, datetime, timezone, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree

URL = "https://github.com/users/Mustafa-Sethji/contributions"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
COLORS = ["#222e54", "#6550b9", "#788dff", "#30bedf", "#64fff1"]


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.target = None
        self.total = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.cells[attrs["id"]] = (date.fromisoformat(attrs["data-date"]), int(attrs["data-level"]))
        if tag == "tool-tip":
            self.target = attrs.get("for")
        if attrs.get("id") == "js-contribution-activity-description":
            self.target = "total"

    def handle_data(self, text):
        if self.target == "total":
            match = re.search(r"([\d,]+)\s+contributions?\b", text)
            if match:
                self.total = int(match[1].replace(",", ""))
        elif self.target and self.target.startswith("contribution-day-"):
            match = re.match(r"(No|[\d,]+) contributions? on ", text.strip())
            if match:
                self.counts[self.target] = int(match[1].replace(",", "").replace("No", "0"))

    def handle_endtag(self, tag):
        if tag in ("tool-tip", "h2"):
            self.target = None


def parse(source):
    calendar = Calendar()
    calendar.feed(source)
    days = sorted((day, calendar.counts[key], level) for key, (day, level) in calendar.cells.items())
    if not 365 <= len(days) <= 372 or sum(n for _, n, _ in days) != calendar.total:
        raise ValueError("GitHub calendar incomplete or total does not match")
    for i, (day, count, level) in enumerate(days):
        if day != days[0][0] + timedelta(days=i) or not 0 <= level <= 4 or bool(count) != bool(level):
            raise ValueError(f"Invalid date or level at {day}")
    return days


def stats(days):
    current = longest = total = 0
    for _, count, _ in days:
        total += count
        current = current + 1 if count else 0
        longest = max(current, longest)
    return total, current, longest


def label(x, y, value, size=20, fill="#c3d4f5", align="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{align}">{value}</text>')


def grid(days, left, top, motion):
    # Start each column on Sunday, including partial weeks at the edges.
    offset = (days[0][0].weekday() + 1) % 7
    parts = []
    route = []
    last_label = -4
    for index, (day, count, level) in enumerate(days, offset):
        week, row = divmod(index, 7)
        x, y = left + 20 * week, top + 20 * row
        starts_month = day.day == 1 or (week == 0 and row == 0 and day.day <= 10)
        if starts_month and week - last_label >= 3 and len(days) + offset - index > 12:
            parts.append(label(x, top - 14, day.strftime("%b"), 19))
            last_label = week
        parts.append(f'<rect x="{x}" y="{y}" width="16" height="16" rx="4" fill="{COLORS[level]}">'
                     f'<title>{day} · {count}</title></rect>')
        route.append((week, -row if week % 2 else row, x+8, y+8))
    if not motion:
        return parts
    path = "M" + " ".join(f"{x},{y}" for _, _, x, y in sorted(route))
    # A tapered stroke follows the real calendar cells. No moving overlay in static views.
    parts.append(f'<g class="snake" fill="none" stroke-linecap="round" display="none">'
                 f'<path id="track{top}" d="{path}"/>')
    for i in range(11):
        color = "#f9ffff" if i == 0 else "#95f4ff"
        parts.append(f'<use href="#track{top}" stroke="{color}" stroke-width="{14-i}" '
                     f'opacity="{1-i*.067:.2f}" stroke-dasharray="6 9999" '
                     f'style="animation-duration:{len(days)/9:.2f}s;animation-delay:{i*.066-3:.3f}s"/>')
    parts.append("</g>")
    return parts


def render(days, mobile, motion=True):
    total, current, longest = stats(days)
    w, h = (612, 620) if mobile else (1120, 378)
    desc = (f"{total:,} contributions, current streak {current} days, longest streak "
            f"{longest} days from {days[0][0]} to {days[-1][0]}")
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" role="img" aria-label="{desc}">',
           f'<title>{desc}</title>',
           '<style>text{font-family:Arial,Helvetica,sans-serif}'
           '@media (prefers-reduced-motion:no-preference){.snake{display:inline}'
           '.snake use{animation:travel linear infinite}}'
           f'@keyframes travel{{from{{stroke-dashoffset:160}}to{{stroke-dashoffset:-{(len(days)//2 if mobile else len(days))*20+180}}}}}'
           '</style>', f'<rect width="{w}" height="{h}" rx="20" fill="#0c122c"/>']
    for i, (value, name) in enumerate([(total, "Contributions"), (current, "Current streak"), (longest, "Longest streak")]):
        x = round(w*(2*i+1)/6)
        unit = "" if not i else " day" if value == 1 else " days"
        svg.append(label(x, 60, f"{value:,}{unit}", 36 if mobile else 42, "#fafaff", "middle"))
        svg.append(label(x, 94, name, 22, align="middle"))
    if mobile:
        split = 26*7 - (days[0][0].weekday()+1) % 7
        svg += grid(days[:split], 38, 168, motion)
        svg += grid(days[split:], 38, 380, motion)
    else:
        cols = (len(days)+(days[0][0].weekday()+1) % 7+6)//7
        svg += grid(days, (w-cols*20)//2+2, 166, motion)
    span = f"{days[0][0]:%d %b %Y} – {days[-1][0]:%d %b %Y}"
    svg += [label(32, h-32, span, 21), label(w-246, h-32, "Less")]
    for i, color in enumerate(COLORS):
        svg.append(f'<rect x="{w-192+21*i}" y="{h-47}" width="16" height="16" rx="4" fill="{color}"/>')
    svg += [label(w-77, h-32, "More"), "</svg>"]
    return "\n".join(svg)+"\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, help="Replay a saved GitHub calendar response")
    args = parser.parse_args()
    if args.input:
        source = args.input.read_text(encoding="utf-8")
    else:
        request = Request(URL, headers={"User-Agent": "Mustafa-Sethji-profile", "Accept-Language": "en"})
        with urlopen(request, timeout=30) as response:
            source = response.read().decode("utf-8")
    days = parse(source)
    if not args.input and abs((days[-1][0]-datetime.now(timezone.utc).date()).days) > 1:
        raise ValueError("Calendar is stale")
    files = {"activity.svg": render(days, False), "activity-mobile.svg": render(days, True)}
    files["activity-still.svg"] = render(days, False, False)
    files["activity-mobile-still.svg"] = render(days, True, False)
    for svg in files.values():
        ElementTree.fromstring(svg)
    for name, svg in files.items():
        (ASSETS / name).write_text(svg, encoding="utf-8")
    print(days[0][0], days[-1][0], stats(days))


if __name__ == "__main__":
    main()

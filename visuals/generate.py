"""Draw every README visual into assets/ from data/profile.json.

Text becomes outlines, so it looks the same everywhere.
"""

import argparse
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sky
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
FILES_DRAWN: dict[str, str] = {}
DATA = json.loads((HERE / "data" / "profile.json").read_text(encoding="utf-8"))
# One palette colours everything: ground for every panel, deep and mid for depth, soft for quiet text,
# glow as the accent.
PALETTES = {
    "ink": {"ground": "#1c1d21", "deep": "#111215", "mid": "#42444d", "soft": "#b1b3bb", "glow": "#ffe3a3"},
    "azurite": {"ground": "#17466b", "deep": "#0e3150", "mid": "#33709d", "soft": "#b4d1e5", "glow": "#ffe3a3"},
    "cinnabar": {"ground": "#b52a19", "deep": "#8c1d0f", "mid": "#d4604c", "soft": "#fbcfc6", "glow": "#ffe3a3"},
}
P = dict(PALETTES["ink"])
FILES = {
    "han": "NotoSerifSC-Bold-subset.ttf",
    "body": "InstrumentSans-500-subset.ttf",
    "bold": "InstrumentSans-700-subset.ttf",
    "display": "Gloock-subset.ttf",
}
FONTS = {key: TTFont(HERE / "fonts" / name) for key, name in FILES.items()}


def outline(text: str, size: float, font: str) -> tuple[list, float]:
    """Return the glyphs of a line as (font, glyph name, x offset) plus the total width; Chinese falls back to Han."""
    glyphs, x = [], 0.0
    for char in text:
        face = FONTS[font] if ord(char) in FONTS[font].getBestCmap() else FONTS["han"]
        name = face.getBestCmap()[ord(char)]
        glyphs.append((face, name, x))
        x += face["hmtx"][name][0] * size / face["head"].unitsPerEm
    return glyphs, x


def text(
    content: str,
    x: float,
    y: float,
    size: float,
    font: str = "body",
    fill: str = "#fff",
    anchor: str = "start",
    extra: str = "",
) -> str:
    """Return a <path> holding a line of text, with its baseline at y."""
    glyphs, width = outline(content, size, font)
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    parts = []
    for face, name, dx in glyphs:
        scale, pen = (
            size / face["head"].unitsPerEm,
            SVGPathPen(face.getGlyphSet(), ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip(".")),
        )
        face.getGlyphSet()[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + dx, y)))
        parts.append(pen.getCommands())
    return f'<path fill="{fill}" d="{"".join(parts)}"{extra}/>'


def wrap(content: str, size: float, width: float, font: str = "body") -> list[str]:
    """Break text into lines no wider than width."""
    lines = [""]
    for word in content.split():
        trial = f"{lines[-1]} {word}".strip()
        if outline(trial, size, font)[1] > width and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def block(content: str, x: float, y: float, size: float, width: float, leading: float, **style: str) -> str:
    """Return wrapped text."""
    lines = wrap(content, size, width, style.get("font", "body"))
    return "".join(text(line, x, y + i * leading, size, **style) for i, line in enumerate(lines))


def dots(points: list[tuple[float, float]], radius: float) -> str:
    """Return path data for many round dots, drawn as zero-length strokes."""
    return "".join(f"M{x:.1f},{y:.1f}h0" for x, y in points)


def save(name: str, width: int, height: int, title: str, style: str, body: str, radius: int = 14, gap: int = 0) -> None:
    """Keep one self-contained SVG for writing; gap adds empty space below, which keeps stacked images apart."""
    motion = f"@media(prefers-reduced-motion:no-preference){{{style}}}" if style else ""
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height + gap}" width="{width}" '
        f'height="{height + gap}" role="img">'
        f"<title>{title}</title><style>"
        f".still{{display:none}}@media(prefers-reduced-motion:reduce){{.still{{display:inline}}"
        f".moving{{display:none}}}}{motion}</style>"
        f'<clipPath id="c"><rect width="{width}" height="{height}" rx="{radius}"/></clipPath><g '
        f'clip-path="url(#c)">{body}</g>'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{radius}" fill="none" stroke="#fff" '
        f'stroke-opacity=".14"/></svg>'
    )
    FILES_DRAWN[name] = svg


def moon_shape(radius: float, elongation: float) -> str:
    """Return path data for the lit part of the Moon, bright side towards +x."""
    cos = math.cos(math.radians(elongation))
    sweep = 1 if cos < 0 else 0
    return f"M0,{-radius}A{radius},{radius} 0 0 1 0,{radius}A{abs(cos) * radius:.2f},{radius} 0 0 {sweep} 0,{-radius}Z"


# --- Banner -----------------------------------------------------------------------------------------------------------


def sky_disc(scale: float, now: datetime, start_angle: float) -> tuple[str, str]:
    """Return the turning star chart, centred on 0,0, and the name of the mansion the Moon is in."""
    year = now.year + now.timetuple().tm_yday / 365
    edge = 145 * scale  # the chart reaches declination -55, like the Suzhou chart

    def place(ra: float, dec: float) -> tuple[float, float]:
        radius, angle = (90 - dec) * scale, -math.radians(ra)
        return radius * math.cos(angle), radius * math.sin(angle)

    def star(position: tuple[float, float]) -> tuple[float, float]:
        return place(*sky.precess(*position, year))

    sun_lon, moon_lon, moon_lat = sky.sun_and_moon(now)
    moon_ra, moon_dec = sky.to_equatorial(moon_lon, moon_lat)
    home = sky.mansion_of(moon_ra, year)

    out = [
        f'<circle r="{edge + 44 * scale / 2.7:.1f}" fill="{P["deep"]}"/><circle r="{edge:.1f}" fill="{P["ground"]}"/>'
    ]
    # reference-star spokes, stopping short of the pole as on the old charts
    spokes = [(name, sky.precess(*sky.chain(ref)[0], year)[0]) for name, ref, _ in sky.MANSIONS]
    rim = edge + 44 * scale / 2.7
    lines = ""
    for _, ra in spokes:
        (x1, y1), (x2, y2) = place(ra, 55), (rim * math.cos(math.radians(-ra)), rim * math.sin(math.radians(-ra)))
        lines += f"M{x1:.1f},{y1:.1f}L{x2:.1f},{y2:.1f}"
    out.append(f'<g fill="none" stroke="#fff" stroke-opacity=".34"><path d="{lines}"/><circle r="{35 * scale:.1f}"/>')
    out.append(
        f'<circle r="{90 * scale:.1f}"/><circle r="{edge:.1f}" stroke-opacity=".8"/><circle r="{rim:.1f}" '
        f'stroke-opacity=".8"/></g>'
    )
    ecliptic = "L".join("{:.1f},{:.1f}".format(*place(*sky.to_equatorial(lon))) for lon in range(0, 360, 4))
    out.append(
        f'<path d="M{ecliptic}Z" fill="none" stroke="{P["glow"]}" stroke-opacity=".75" stroke-dasharray="2 5" '
        f'stroke-linecap="round"/>'
    )

    # all stars down to magnitude 4.5
    for low, high, size, alpha in ((-2, 1.5, 5.4, 1), (1.5, 2.6, 3.9, 1), (2.6, 3.6, 2.7, 0.85), (3.6, 4.51, 1.7, 0.6)):
        points = [star((s[0], s[1])) for s in sky.STARS if low <= s[2] < high and s[1] > -54]
        out.append(
            f'<path d="{dots(points, size)}" stroke="#fff" stroke-opacity="{alpha}" '
            f'stroke-width="{size * scale / 2.7:.1f}" stroke-linecap="round"/>'
        )

    # mansion figures
    for name, _, chains in sky.MANSIONS:
        points = [[star(p) for p in sky.chain(c)] for c in chains]
        path = "".join("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in line) for line in points)
        colour = P["glow"] if name == home else "#fff"
        out.append(f'<g fill="none" stroke="{colour}" stroke-linecap="round"{' class="f"' if name == home else ""}>')
        out.append(f'<path d="{path}" stroke-width="{1.9 if name == home else 1.2}" stroke-linejoin="round"/>')
        out.append(
            f'<path d="{dots([p for line in points for p in line], 0)}" stroke-width="{4.4 * scale / 2.7:.1f}"/></g>'
        )

    # names on the rim, in the middle of each span, nudged apart where spans are narrow
    middles = []
    for index, (name, ra) in enumerate(spokes):
        following = spokes[(index + 1) % 28][1]
        width = (following - ra) % 360
        middles.append([name, ra + (width if width < 180 else width - 360) / 2])
    gap = 7.6
    for _ in range(60):
        for index in range(28):
            left, right = middles[index], middles[(index + 1) % 28]
            short = gap - ((right[1] - left[1] + 180) % 360 - 180)
            if short > 0:
                left[1] -= short / 2
                right[1] += short / 2
    size = 27 * scale / 2.7
    for name, ra in middles:
        turn = 90 - ra
        label = text(name, 0, -edge - 11 * scale / 2.7, size, "han", P["glow"] if name == home else "#fff", "middle")
        out.append(f'<g transform="rotate({turn:.1f})">{label}</g>')

    # the Moon, bright side facing the Sun
    x, y = place(moon_ra, moon_dec)
    elongation = (moon_lon - sun_lon) % 360
    ahead = place(*sky.to_equatorial(moon_lon + (-3 if elongation < 180 else 3), moon_lat))
    tilt = math.degrees(math.atan2(ahead[1] - y, ahead[0] - x))
    r = 17 * scale / 2.7
    out.append(
        f'<g transform="translate({x:.1f},{y:.1f}) rotate({tilt:.1f})"><circle r="{r + 9:.1f}" '
        f'fill="{P["glow"]}" fill-opacity=".16"/>'
        f'<circle r="{r:.1f}" fill="{P["deep"]}"/><path d="{moon_shape(r, elongation)}" fill="{P["glow"]}"/></g>'
    )
    moon_angle = math.degrees(math.atan2(y, x))
    disc = f'<g transform="rotate({start_angle - moon_angle:.1f})"><g class="sky">{"".join(out)}</g></g>'
    return disc, home


# stepped turning keeps the redraw cost low: about six small moves a second
BANNER_CSS = (
    ".sky{animation:t 720s steps(4320) infinite}@keyframes t{to{transform:rotate(-360deg)}}"
    ".f{animation:g 6s steps(8) infinite alternate}@keyframes g{from{opacity:.55}to{opacity:1}}"
)


def banner() -> None:
    """Draw the wide banner and the phone banner."""
    now = datetime.fromisoformat(DATA["date"]).replace(hour=20, tzinfo=timezone(timedelta(hours=4)))  # 8 PM in Dubai
    title = (
        "Jinyang Wang, AI Engineer at Presight (G42). "
        "A turning star chart of the 28 lunar mansions with today&apos;s Moon."
    )
    for name, width, height, cx, cy, scale, layout in (
        ("banner.svg", 1200, 440, 850, 432, 2.62, (56, 112, 98, 100, 27)),
        ("banner-phone.svg", 720, 710, 360, 652, 2.5, (44, 108, 98, 88, 29)),
    ):
        disc, home = sky_disc(scale, now, -58)
        x, y, size, leading, small = layout
        body = f'<rect width="{width}" height="{height}" fill="{P["ground"]}"/>'
        body += f'<g transform="translate({cx},{cy})">{disc}</g>'
        if name == "banner.svg":
            body += text("Jinyang", x, y, size, "display") + text("Wang", x, y + leading, size, "display")
            body += text("AI Engineer at Presight (G42)", x, y + leading + 54, small)
            body += text(DATA["lunar_date"], x, height - 82, 34, "han", P["glow"]) + text(
                f"今夜月在{home}宿", x, height - 42, 25, "han", P["glow"]
            )
        else:
            body += text("Jinyang Wang", x, y, size, "display") + text(
                "AI Engineer at Presight (G42)", x, y + 50, small
            )
            body += text(
                f"{DATA['lunar_date']}　今夜月在{home}宿".replace("　", " · "), x, y + 96, 28, "han", P["glow"]
            )
        save(name, width, height, title, BANNER_CSS, body, 18)


# --- Project cards ----------------------------------------------------------------------------------------------------

W, H = 418, 216


def card(name: str, heading: str, copy: str, note: str, art: str, style: str, title: str) -> None:
    """Draw one project card: words on the left, a picture on the right."""
    body = f'<rect width="{W}" height="{H}" fill="{P["ground"]}"/>{art}' + text(heading, 24, 50, 29, "display")
    body += block(copy, 24, 84, 17, 208, 23) + text(note, 24, H - 24, 15.5, "bold", P["glow"])
    save(name, W, H, title, style, body, gap=5)


def cards() -> None:
    """Draw the four project cards."""
    ground, deep, mid, soft, glow = (P[key] for key in ("ground", "deep", "mid", "soft", "glow"))

    # lunar-lite: the Moon going through a whole month
    r, k = 104, 0.5523

    def lune(limb: float, inner: float) -> str:
        def half(a: float, s: int) -> str:
            top = f"C{a * k:.1f},{-r * s} {a:.1f},{-r * k * s:.1f} {a:.1f},0"
            return f"{top}C{a:.1f},{r * k * s:.1f} {a * k:.1f},{r * s} 0,{r * s}"

        return f"M0,{-r}{half(limb, 1)}{half(inner, -1)}Z"

    steps = [math.cos(math.pi * i / 12) * r for i in range(13)]
    shapes = [lune(r, s) for s in steps] + [lune(s, -r) for s in steps]
    times = ";".join(f"{(i if i < 13 else i - 1) / 24:.4f}" for i in range(26))
    seas = "".join(
        f'<circle cx="{x}" cy="{y}" r="{q}"/>'
        for x, y, q in ((-38, -34, 24), (4, -48, 15), (34, 12, 20), (-14, 34, 12), (-52, 22, 9))
    )
    art = (
        f'<g transform="translate(348,96)"><circle r="{r}" fill="{deep}"/>'
        f'<path class="moving" fill="{glow}" d="{lune(r, -r * 0.5)}"><animate attributeName="d" dur="24s" '
        f'begin="-16.5s" repeatCount="indefinite" '
        f'keyTimes="{times}" values="{";".join(shapes)}"/></path><path class="still" fill="{glow}" '
        f'd="{lune(r, -r * 0.5)}"/>'
        f'<g fill="{ground}" fill-opacity=".16">{seas}</g></g>'
    )
    thousands = DATA["lunar_lite_downloads"] // 1000
    card(
        "card-lunar-lite.svg",
        "lunar-lite",
        "Chinese lunisolar calendar for Rust and Python",
        f"{thousands}k downloads on crates.io",
        art,
        "",
        f"lunar-lite: Chinese lunisolar calendar for Rust and Python, {thousands}k downloads on crates.io",
    )

    # people-context: people linked around one person
    people = [
        (318, 104, 25, glow),
        (276, 30, 14, soft),
        (366, 34, 17, "#fff"),
        (388, 128, 15, soft),
        (334, 184, 16, "#fff"),
        (262, 158, 13, soft),
    ]
    links = (
        "".join(f"M{people[0][0]},{people[0][1]}L{x},{y}" for x, y, _, _ in people[1:])
        + "M276,30L366,34M388,128L334,184"
    )
    figures = ""
    for index, (x, y, q, tone) in enumerate(people):
        figures += (
            f'<g transform="translate({x},{y})"><circle r="{q}" fill="{deep}"/><clipPath id="p{index}"><circle '
            f'r="{q}"/></clipPath>'
            f'<g clip-path="url(#p{index})" fill="{tone}"><circle cy="{-q * 0.22:.1f}" r="{q * 0.4:.1f}"/>'
            f'<ellipse cy="{q * 0.98:.1f}" rx="{q * 0.74:.1f}" ry="{q * 0.66:.1f}"/></g>'
            f'<circle r="{q}" fill="none" stroke="{tone}" stroke-width="2"/></g>'
        )
    art = (
        f'<path d="{links}" stroke="{mid}" stroke-width="2" fill="none"/>'
        f'<path class="p" d="{links}" stroke="{glow}" stroke-width="3" stroke-linecap="round" '
        f'stroke-dasharray="0 200" fill="none"/>{figures}'
    )
    stars = DATA["people_context_stars"]
    card(
        "card-people-context.svg",
        "people-context",
        "Local-first memory for AI agents about the people in your life",
        f"{stars} stars · MCP Registry",
        art,
        ".p{stroke-dasharray:7 193;animation:p 7s linear infinite}@keyframes p{from{stroke-dashoffset:200}"
        "to{stroke-dashoffset:0}}",
        f"people-context: local-first memory for AI agents about the people in your life, {stars} GitHub stars",
    )

    # DocSafeWallet: travel documents sliding into a wallet
    def paper(fill: str, inner: str) -> str:
        return f'<rect x="-46" y="-62" width="92" height="124" rx="8" fill="{fill}"/>{inner}'

    passport = paper(
        glow,
        f'<g fill="none" stroke="{ground}" stroke-width="2.4"><circle cy="-14" r="20"/><ellipse cy="-14" '
        f'rx="8.5" ry="20"/><path d="M-20,-14h40M-26,22h52M-17,32h34"/></g>',
    )
    permit = paper(
        "#fff",
        f'<rect x="-34" y="-50" width="30" height="34" rx="3" fill="{mid}"/><path '
        f'd="M6,-44h28M6,-34h28M6,-24h18M-34,-4h68M-34,6h52" stroke="{mid}" stroke-opacity=".6" stroke-width="3.4"/>',
    )
    art = (
        f'<path d="M244,100h152a14 14 0 0 1 14 14v60H232v-60a14 14 0 0 1 12-14Z" fill="{deep}"/>'
        f'<g transform="translate(354,84) rotate(9)"><g class="b">{permit}</g></g><g '
        f'transform="translate(300,92) rotate(-7)"><g class="a">{passport}</g></g>'
        f'<path d="M244,122h152a14 14 0 0 1 14 14v52a14 14 0 0 1-14 14H244a14 14 0 0 1-14-14v-52a14 14 0 0 1 '
        f'14-14Z" fill="{mid}"/>'
        f'<path d="M241,132h158M241,192h158" stroke="{soft}" stroke-width="1.6" stroke-dasharray="5 5" fill="none"/>'
        f'<path d="M410,146h-34a16 16 0 0 0 0 32h34Z" fill="{deep}"/><circle cx="377" cy="162" r="6" fill="{glow}"/>'
    )
    card(
        "card-docsafewallet.svg",
        "DocSafeWallet",
        "Private iOS wallet for the family’s passports, IDs and visas",
        "Free on the App Store",
        art,
        ".a,.b{animation:d 7s ease-in-out infinite}.b{animation-delay:-3.4s}@keyframes "
        "d{0%,12%,100%{transform:translateY(0)}45%,65%{transform:translateY(34px)}}",
        "DocSafeWallet: free, private iOS wallet for the family&apos;s passports, IDs and visas",
    )

    # buddy: the sprout on its beach, a boat for each working session and a bottle for a finished one
    tones = {"B": glow, "E": deep, "W": "#fff", "S": soft, "M": mid}

    def pixels(rows: str, cell: float) -> str:
        """Turn rows of letters into squares, one path per colour."""
        cells = [(col, row, letter) for row, line in enumerate(rows.split()) for col, letter in enumerate(line)]
        paths = (
            (
                tone,
                "".join(
                    f"M{col * cell:g},{row * cell:g}h{cell:g}v{cell:g}h-{cell:g}Z"
                    for col, row, found in cells
                    if found == letter
                ),
            )
            for letter, tone in tones.items()
        )
        return "".join(f'<path fill="{tone}" d="{path}"/>' for tone, path in paths if path)

    sprout = pixels(
        ".........WWWW..... ........WWWWW..... ........SW........ ........S......... ......BBBBBB...... "
        "....BBBBBBBBBB.... "
        "...BBBBBBBBBBBB... ..BBBBBBBBBBBBBB.. .BBBEEBBBBBBEEBBB. .BBEBBEBBBBEBBEBB. .BBBBBBBEEBBBBBBB. "
        ".BBBBBBBBBBBBBBBB. "
        "..BBWWWWWWWWWWBB.. ...SSS......SSS...",
        6,
    )
    boat = pixels("...W... ..WW... .WWW.W. .WWW.WW ....... SSSSSSS .SSSSS.", 5)
    bottle = pixels("SSSSS.. SWWWSSB SWWWSSB SSSSS..", 5)
    water = "M274,72h40M352,72h66M262,84h70M352,84h30M394,84h24M284,96h30M340,96h78"
    sand = "M238,196h22M272,196h8M404,196h14M250,206h10M284,206h40M340,206h12M366,206h52"
    art = (
        f'<path d="{water}{sand}" stroke="{mid}" stroke-width="5" fill="none"/>'
        f'<g transform="translate(262,34)"><g class="s">{boat}</g></g><g transform="translate(362,30)"><g '
        f'class="s t">{boat}</g></g>'
        f'<g transform="translate(238,164)"><g class="s">{bottle}</g></g><g transform="translate(292,112)"><g '
        f'class="h">{sprout}</g></g>'
    )
    card(
        "card-buddy.svg",
        "buddy",
        "A terminal pet that shows which Claude Code or Codex session needs you",
        "Early release on crates.io",
        art,
        ".s{animation:s 4s steps(2,jump-none) infinite alternate}.t{animation-delay:-2.5s}@keyframes "
        "s{to{transform:translateY(5px)}}"
        ".h{animation:h 5s infinite}@keyframes "
        "h{0%,8%,16%,100%{transform:translateY(0);animation-timing-function:ease-out}"
        "4%,12%{transform:translateY(-10px);animation-timing-function:ease-in}}",
        "buddy: a terminal pet that shows which Claude Code or Codex session is waiting for you",
    )


# --- Open source contributions ----------------------------------------------------------------------------------------


def month_range(first: str, last: str) -> list[str]:
    """Return every month from first to last, as YYYY-MM."""
    year, month, months = int(first[:4]), int(first[5:]), []
    while f"{year}-{month:02}" <= last:
        months.append(f"{year}-{month:02}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def is_list(repo: str) -> bool:
    """Tell a curated awesome list from a code project."""
    return repo.split("/")[1].startswith("awesome-")


def short(number: int) -> str:
    """Format a star count: 342469 becomes 342k."""
    if number >= 10000:
        return f"{number / 1000:.0f}k"
    return f"{number / 1000:.1f}k" if number >= 1000 else str(number)


def contributions() -> None:
    """Draw the two halves of the contributions graphic on the same ground as the cards."""
    merged, repos, soft, glow = DATA["merged"], DATA["repos"], P["soft"], P["glow"]

    def ring(x: float, y: float, r: float) -> str:
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r - 1:.1f}" fill="none" stroke="#fff" stroke-width="1.8"/>'

    def disc(x: float, y: float, r: float) -> str:
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{glow}"/>'

    lists = sum(is_list(m["repo"]) for m in merged)
    months = month_range(min(m["month"] for m in merged), max(m["month"] for m in merged))
    height, left, right = 404, 24, W - 24
    back = f'<rect width="{W}" height="{height}" fill="{P["ground"]}"/>'

    total = str(len(merged))
    body = back + text(total, left - 2, 92, 84, "display")
    body += block(
        f"pull requests merged into {len(repos)} repositories I don’t own",
        left + outline(total, 84, "display")[1] + 14,
        54,
        17,
        236,
        24,
    )
    body += disc(left + 6, 129, 6.5) + text(
        f"{len(merged) - lists} in code projects", left + 20, 134.5, 15.5, "bold", glow
    )
    body += ring(left + 178, 129, 6.5) + text(f"{lists} in awesome lists", left + 192, 134.5, 15.5, "bold")
    base, step = 352, (right - left) / len(months)
    tallest = max(sum(m["month"] == month for m in merged) for month in months)
    pitch = min(16.6, 190 / tallest)  # busy months squeeze the dots so the columns stay below the legend
    radius = min(7.2, step / 2 - 1.6, pitch / 2 - 0.9)
    for index, month in enumerate(months):
        x = left + step * (index + 0.5)
        for level, listed in enumerate(sorted(is_list(m["repo"]) for m in merged if m["month"] == month)):
            y = base - 10 - radius - level * pitch
            dot = (ring if listed else disc)(x, y, radius)
            body += f'<g class="d" style="animation-delay:{index * 0.06 + level * 0.05:.2f}s">{dot}</g>'
        when = datetime.strptime(month, "%Y-%m")
        if index in (0, len(months) - 1) or when.month in (1, 5, 9) and 1 < index < len(months) - 2:
            label = when.strftime("%b %Y") if index == 0 or when.month == 1 else when.strftime("%b")
            anchor = "start" if index == 0 else "end" if index == len(months) - 1 else "middle"
            body += text(
                label,
                left if index == 0 else right if index == len(months) - 1 else x,
                base + 24,
                14.5,
                "body",
                soft,
                anchor,
            )
    body += f'<path d="M{left},{base}H{right}" stroke="{P["mid"]}" stroke-width="1.5"/>'
    drop = ".d{animation:d .5s ease-out backwards}@keyframes d{from{transform:translateY(-14px)}}"
    save(
        "contributions.svg",
        W,
        height,
        f"{total} pull requests merged into {len(repos)} repositories",
        drop,
        body,
        gap=5,
    )

    body, y = back + text("Repository", left, 40, 14.5, "body", soft), 69
    body += text("Merged", right - 62, 40, 14.5, "body", soft, "end") + text(
        "Stars", right, 40, 14.5, "body", soft, "end"
    )
    shown = repos if len(repos) <= 12 else repos[:11]
    lines = len(shown) + (len(repos) > len(shown))
    leading = min(31, 308 / max(lines - 1, 1))
    for repo in shown:
        listed, (owner, name) = is_list(repo["repo"]), repo["repo"].split("/")
        name = f"{name} ({owner})" if name == "awesome-mcp-servers" else name
        body += (ring if listed else disc)(left + 6, y - 5, 5.6) + text(
            name, left + 20, y, 15, "bold" if repo["count"] > 1 else "body"
        )
        body += text(str(repo["count"]), right - 62, y, 15.5, "bold", "#fff", "end") + text(
            short(repo["stars"]), right, y, 15.5, "body", "#fff", "end"
        )
        if repo is not repos[-1]:
            body += f'<path d="M{left},{y + leading / 2 - 5:.1f}H{right}" stroke="{P["mid"]}" stroke-opacity=".8"/>'
        y += leading
    if len(repos) > len(shown):
        body += text(f"and {len(repos) - len(shown)} more", left + 20, y, 15, "body", soft)
    save("repositories.svg", W, height, "Merged pull requests and stars by repository", "", body, gap=5)


def main() -> None:
    """Draw everything first and write it only when all of it worked, so a failure leaves the old images alone."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--palette", choices=PALETTES, default="ink")
    parser.add_argument("--out", type=Path, default=HERE.parent / "assets")
    options = parser.parse_args()
    P.update(PALETTES[options.palette])
    banner()
    cards()
    contributions()
    options.out.mkdir(parents=True, exist_ok=True)
    for name, svg in FILES_DRAWN.items():
        (options.out / name).write_text(svg, encoding="utf-8")
        print(f"{name:26} {len(svg) / 1024:6.1f} KB")


if __name__ == "__main__":
    main()

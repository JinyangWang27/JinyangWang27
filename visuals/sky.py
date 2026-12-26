"""Small astronomy helpers for the banner: star lookup, precession, and a low-precision Sun and Moon."""

import json
import math
from datetime import datetime
from pathlib import Path

STARS = json.loads((Path(__file__).parent / "data" / "stars.json").read_text(encoding="utf-8"))
OBLIQUITY = 23.44

# The 28 lunar mansions: name, reference star (距星), and the chains of stars that draw the figure.
# Stars are written as "constellation designation"; numbers are Flamsteed numbers.
# 翼 is simplified, and 奎 leaves out faint 65 Psc.
MANSIONS = [
    ("角", "Vir α", ["Vir α ζ"]),
    ("亢", "Vir κ", ["Vir κ ι φ λ"]),
    ("氐", "Lib α²", ["Lib α² ι γ β α²"]),
    ("房", "Sco π", ["Sco β¹ δ π ρ"]),
    ("心", "Sco σ", ["Sco σ α τ"]),
    ("尾", "Sco μ¹", ["Sco μ¹ ε ζ² η θ ι¹ κ λ υ"]),
    ("箕", "Sgr γ²", ["Sgr γ² δ ε η γ²"]),
    ("斗", "Sgr φ", ["Sgr μ λ φ σ τ ζ φ"]),
    ("牛", "Cap β", ["Cap ξ² α² β π ο ρ β"]),
    ("女", "Aqr ε", ["Aqr ε μ 4 3 ε"]),
    ("虚", "Aqr β", ["Aqr β Equ α"]),
    ("危", "Aqr α", ["Aqr α Peg θ ε"]),
    ("室", "Peg α", ["Peg α β"]),
    ("壁", "Peg γ", ["Peg γ And α"]),
    ("奎", "And ζ", ["And η ζ ε δ π ν μ β Psc σ τ 91 υ φ χ ψ¹ And η"]),
    ("娄", "Ari β", ["Ari γ β α"]),
    ("胃", "Ari 35", ["Ari 35 39 41 35"]),
    ("昴", "Tau 17", ["Tau 17 19 20 25 27", "Tau 17 23 25"]),
    ("毕", "Tau ε", ["Tau ε δ³ δ¹ γ θ² 71 α", "Tau γ λ"]),
    ("觜", "Ori φ¹", ["Ori λ φ¹ φ² λ"]),
    ("参", "Ori δ", ["Ori α γ δ β κ ζ α", "Ori δ ε ζ"]),
    ("井", "Gem μ", ["Gem μ ν γ ξ", "Gem ε 36 ζ λ", "Gem μ ε", "Gem ν 36", "Gem γ ζ", "Gem ξ λ"]),
    ("鬼", "Cnc θ", ["Cnc θ η γ δ θ"]),
    ("柳", "Hya δ", ["Hya δ σ η ρ ε ζ ω θ"]),
    ("星", "Hya α", ["Hya ι τ² τ¹ α 27 26"]),
    ("张", "Hya υ¹", ["Hya κ υ¹ λ μ φ¹"]),
    ("翼", "Crt α", ["Crt β α δ γ β", "Crt δ ε θ", "Crt γ ζ η"]),
    ("轸", "Crv γ", ["Crv γ ε β δ γ"]),
]


def find(constellation: str, name: str) -> tuple[float, float]:
    """Return RA and Dec (J2000, degrees) of a named star, taking the brightest match."""
    index = 5 if name.isdigit() else 4
    found = [s for s in STARS if s[3] == constellation and s[index] == name]
    if not found:  # the catalogue numbers some pairs (ι¹, ι²) that the lists name without a number
        found = [s for s in STARS if s[3] == constellation and s[index].rstrip("¹²³⁴⁵⁶⁷⁸⁹") == name.rstrip("¹²³")]
    if not found:
        raise KeyError(f"{constellation} {name}")
    star = min(found, key=lambda s: s[2])
    return star[0], star[1]


def chain(text: str) -> list[tuple[float, float]]:
    """Turn 'Aqr β Equ α' into a list of positions."""
    points, constellation = [], ""
    for word in text.split():
        if word[0].isascii() and word[0].isalpha():
            constellation = word
        else:
            points.append(find(constellation, word))
    return points


def days_since_2000(when: datetime) -> float:
    """Days since 2000-01-01 12:00 UTC."""
    return when.timestamp() / 86400 - 10957.5


def to_equatorial(lon: float, lat: float = 0.0) -> tuple[float, float]:
    """Convert ecliptic longitude and latitude to RA and Dec, all in degrees."""
    lon_r, lat_r, eps = math.radians(lon), math.radians(lat), math.radians(OBLIQUITY)
    dec = math.asin(math.sin(lat_r) * math.cos(eps) + math.cos(lat_r) * math.sin(eps) * math.sin(lon_r))
    y = math.sin(lon_r) * math.cos(eps) - math.tan(lat_r) * math.sin(eps)
    return math.degrees(math.atan2(y, math.cos(lon_r))) % 360, math.degrees(dec)


def sun_and_moon(when: datetime) -> tuple[float, float, float]:
    """Return Sun longitude, Moon longitude and Moon latitude of date (good to about 0.3 degrees)."""
    d = days_since_2000(when)

    def sin(degrees: float) -> float:
        return math.sin(math.radians(degrees))

    g = 357.529 + 0.98560028 * d
    sun = 280.459 + 0.98564736 * d + 1.915 * sin(g) + 0.020 * sin(2 * g)
    mean, anomaly = 218.316 + 13.17639648 * d, 134.963 + 13.06499295 * d
    elong, node = 297.850 + 12.19074912 * d, 93.272 + 13.22935024 * d
    moon = (
        mean
        + 6.289 * sin(anomaly)
        + 1.274 * sin(2 * elong - anomaly)
        + 0.658 * sin(2 * elong)
        + 0.214 * sin(2 * anomaly)
        - 0.186 * sin(g)
        - 0.114 * sin(2 * node)
    )
    return sun % 360, moon % 360, 5.128 * sin(node)


def precess(ra: float, dec: float, year: float) -> tuple[float, float]:
    """Move a J2000 position to the equator of another year by shifting ecliptic longitude."""
    eps, ra_r, dec_r = math.radians(OBLIQUITY), math.radians(ra), math.radians(dec)
    lat = math.asin(math.sin(dec_r) * math.cos(eps) - math.cos(dec_r) * math.sin(eps) * math.sin(ra_r))
    lon = math.atan2(math.sin(ra_r) * math.cos(eps) + math.tan(dec_r) * math.sin(eps), math.cos(ra_r))
    return to_equatorial(math.degrees(lon) + (year - 2000) * 50.29 / 3600, math.degrees(lat))


def mansion_of(ra: float, year: float) -> str:
    """Return the mansion whose span of right ascension holds a position."""
    starts = [(name, precess(*chain(star)[0], year)[0]) for name, star, _ in MANSIONS]
    starts = [(name, start) for name, start in starts if name != "觜"]  # 觜 has no width left in this era
    return min(starts, key=lambda item: (ra - item[1]) % 360)[0]

#!/usr/bin/env python3
"""Generate animated GitHub profile SVG cards into profile/cards/.

Every SVG is sandbox-safe (zero JavaScript, CSS @keyframes + SMIL only, every
& escaped), subsets Bricolage Grotesque 500/700/800 and Fragment Mono to the
exact characters used per card via fontTools, measures text widths from hmtx,
supports prefers-reduced-motion, and renders the settled final frame when
STATIC=1 is set in the environment.
"""

from __future__ import annotations

import base64
import datetime as dt
import html
import io
import json
import logging
import math
import os
import random
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from fontTools import subset as ft_subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter

logging.getLogger("fontTools.subset").setLevel(logging.ERROR)
logging.getLogger("fontTools.ttLib").setLevel(logging.ERROR)

# ---------------------------------------------------------------------------
# Paths & Environment
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = ROOT_DIR / "profile"
CARDS_DIR = PROFILE_DIR / "cards"
FONTS_DIR = PROFILE_DIR / "fonts"
ICONS_PATH = PROFILE_DIR / "icons.json"

STATIC = os.environ.get("STATIC", "0") == "1"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# Theme Palette (strictly warm charcoal + tangerine/butter/sage/blush)
# ---------------------------------------------------------------------------
BG = "#0F1012"
BG_ALT = "#16181C"
BORDER = "#26292E"
TEXT = "#F3EEE6"
MUTED = "#A29C94"
TANGERINE = "#FF8A3D"
BUTTER = "#FFD45C"
SAGE = "#8FD694"
BLUSH = "#FF9EB1"
HEAT_COLORS = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]

# ---------------------------------------------------------------------------
# Editable Personal Profile Config (updated from resume; edit anytime)
# ---------------------------------------------------------------------------
PROFILE: dict[str, Any] = {
    "name": "Padalinga Praveen T",
    "username": "Padalingapraveen",
    "roles": [
        "AI & ML Engineer",
        "Cybersecurity Researcher",
        "Full-Stack Developer",
        "Deep Learning Builder",
    ],
    "location": "Coimbatore, India",
    "college": "Sri Krishna College of Technology · B.E. CSE (2023–2027)",
    "learning": "GNNs, Agentic RAG & Cloud Security",
    "status": "open to AI/Sec roles",
    "email": "padalingapraveen5@gmail.com",
    "linkedin": "https://www.linkedin.com/in/padalinga-praveen-t14/",
    "portfolio": "https://padalingapraveen.vercel.app/",
    "leetcode": "https://leetcode.com/u/Padalingapraveen/",
    "about_chat": [
        ("q", "Who is Padalinga Praveen T?"),
        ("a", "Final-year CSE (Cybersecurity) student at SKCT (8.02 CGPA) building practical AI & security systems."),
        ("q", "What did you ship at Internmo?"),
        ("a", "NEXORA AI (0.154 ms offline assistant, 453 tests) & an ML/DL churn engine on 1M+ retail rows."),
        ("q", "How about your cybersecurity background?"),
        ("a", "Cyber Security Intern at Tech By Heart — Wireshark packet analysis, threat hunting & Kali Linux."),
        ("q", "What are you building right now?"),
        ("a", "PhishGuard AI (Transformer NLP + GNN SOC platform) & DocuMind AI (local RAG with Llama 3.2)."),
    ],
    "tech_rings": [
        {
            "title": "AI / ML & DATA",
            "core": "AI / ML",
            "color": TANGERINE,
            "tilt": -12,
            "dir": 1,
            "tools": [
                "python", "pytorch", "scikitlearn", "numpy", "pandas", "huggingface",
                "ollama", "langchain", "tensorflow", "keras", "jupyter", "streamlit",
            ],
        },
        {
            "title": "FULL-STACK & DB",
            "core": "FULL-STACK",
            "color": SAGE,
            "tilt": 11,
            "dir": -1,
            "tools": [
                "react", "mui", "fastapi", "flask", "spring", "openjdk",
                "mysql", "postgresql", "javascript", "html5", "css3", "tailwindcss",
            ],
        },
        {
            "title": "SECURITY & CLOUD",
            "core": "SEC / OPS",
            "color": BUTTER,
            "tilt": -12,
            "dir": 1,
            "tools": [
                "kalilinux", "wireshark", "linux", "gnubash", "git", "github",
                "docker", "amazonaws", "googlecloud", "vercel", "visualstudiocode", "anthropic",
            ],
        },
    ],
    # Card 10: 4 resume certifications (replaces CodeChef/GFG/HackerRank per user request)
    "certifications": [
        {
            "title": "Google Cybersecurity",
            "subtitle": "Professional Certificate",
            "detail": "Network Security · SIEM · Linux",
            "badge": "CERTIFIED",
            "icon": "google",
            "bg": TANGERINE,
            "progress": 1.0,
        },
        {
            "title": "IBM Data Science",
            "subtitle": "Professional Certification",
            "detail": "Python · ML · Data Analytics",
            "badge": "CERTIFIED",
            "icon": "ibm",
            "bg": BLUSH,
            "progress": 1.0,
        },
        {
            "title": "AWS Cloud Fundamentals",
            "subtitle": "Cloud Foundations",
            "detail": "IAM · EC2 · S3 · Architecture",
            "badge": "CERTIFIED",
            "icon": "amazonaws",
            "bg": SAGE,
            "progress": 1.0,
        },
        {
            "title": "NASSCOM AI / ML",
            "subtitle": "Certificate Program",
            "detail": "Deep Learning · NLP · XAI",
            "badge": "CERTIFIED",
            "icon": "nasscom",
            "bg": BUTTER,
            "progress": 1.0,
        },
    ],
    # Card 11: 4 pinned-repo style projects from resume
    "projects": [
        {
            "repo": "PhishGuard-AI",
            "desc": "Enterprise phishing detection & real-time SOC platform integrating Transformer NLP, GNNs & XAI.",
            "lang": "Python",
            "tech": ["fastapi", "react", "pytorch"],
            "bg": TANGERINE,
            "url": "https://github.com/Padalingapraveen/PhishGuard-AI",
        },
        {
            "repo": "DocuMind-AI",
            "desc": "RAG-based intelligent document Q&A assistant with page-aware PDF search & local Llama 3.2.",
            "lang": "Python",
            "tech": ["flask", "ollama", "huggingface"],
            "bg": BLUSH,
            "url": "https://github.com/Padalingapraveen/DocuMind-AI",
        },
        {
            "repo": "NEXORA-AI",
            "desc": "Explainable offline virtual assistant with hybrid intent recognition & contextual memory (0.154 ms).",
            "lang": "Python",
            "tech": ["python", "scikitlearn", "numpy"],
            "bg": SAGE,
            "url": "https://github.com/Padalingapraveen/NEXORA-AI",
        },
        {
            "repo": "College-Feedback-System",
            "desc": "Full-stack digital feedback management platform built collaboratively with REST APIs & React UI.",
            "lang": "Java",
            "tech": ["spring", "react", "mysql"],
            "bg": BUTTER,
            "url": "https://github.com/Padalingapraveen/College-Feedback-System",
        },
    ],
    # Card 12: 7 link buttons (no CodeChef/GFG/HackerRank)
    "links": [
        {"label": "GitHub", "icon": "github", "color": TANGERINE, "url": "https://github.com/Padalingapraveen"},
        {"label": "LinkedIn", "icon": "linkedin", "color": BUTTER, "url": "https://www.linkedin.com/in/padalinga-praveen-t14/"},
        {"label": "Portfolio", "icon": "globe", "color": SAGE, "url": "https://padalingapraveen.vercel.app/"},
        {"label": "Email", "icon": "gmail", "color": BLUSH, "url": "mailto:padalingapraveen5@gmail.com"},
        {"label": "LeetCode", "icon": "leetcode", "color": TANGERINE, "url": "https://leetcode.com/u/Padalingapraveen/"},
        {"label": "Repos", "icon": "code", "color": BUTTER, "url": "https://github.com/Padalingapraveen?tab=repositories"},
        {"label": "Connect", "icon": "users", "color": SAGE, "url": "https://github.com/Padalingapraveen?tab=followers"},
    ],
}

# ---------------------------------------------------------------------------
# XML & Color Helpers
# ---------------------------------------------------------------------------
def esc(text: Any) -> str:
    """Escape XML special characters including &."""
    return html.escape(str(text), quote=True)


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, rgb[0])),
        max(0, min(255, rgb[1])),
        max(0, min(255, rgb[2])),
    )


def darken_if_light(hex_color: str, threshold: float = 0.45, factor: float = 0.48) -> str:
    """Darken very light brand colours so icons remain legible on glossy cream spheres."""
    r, g, b = hex_to_rgb(hex_color)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    if lum > threshold:
        return rgb_to_hex((int(r * factor), int(g * factor), int(b * factor)))
    return "#" + hex_color.lstrip("#").upper()


def lerp_color(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    t = max(0.0, min(1.0, t))
    return rgb_to_hex((
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t),
    ))


# ---------------------------------------------------------------------------
# Font Management (fontsource WOFF + fontTools subsetting + hmtx measurement)
# ---------------------------------------------------------------------------
FONT_SPECS = {
    "bricolage_500": {
        "family": "Bricolage Grotesque",
        "weight": 500,
        "filename": "bricolage-grotesque-latin-500-normal.woff",
        "url": "https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-500-normal.woff",
        "npm_rel": "node_modules/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-500-normal.woff",
        "fallback_win": ["C:/Windows/Fonts/segoeuisl.ttf", "C:/Windows/Fonts/segoeui.ttf"],
        "fallback_linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    },
    "bricolage_700": {
        "family": "Bricolage Grotesque",
        "weight": 700,
        "filename": "bricolage-grotesque-latin-700-normal.woff",
        "url": "https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-700-normal.woff",
        "npm_rel": "node_modules/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-700-normal.woff",
        "fallback_win": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
        "fallback_linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    },
    "bricolage_800": {
        "family": "Bricolage Grotesque",
        "weight": 800,
        "filename": "bricolage-grotesque-latin-800-normal.woff",
        "url": "https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-800-normal.woff",
        "npm_rel": "node_modules/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-800-normal.woff",
        "fallback_win": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
        "fallback_linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    },
    "fragment_400": {
        "family": "Fragment Mono",
        "weight": 400,
        "filename": "fragment-mono-latin-400-normal.woff",
        "url": "https://cdn.jsdelivr.net/npm/@fontsource/fragment-mono/files/fragment-mono-latin-400-normal.woff",
        "npm_rel": "node_modules/@fontsource/fragment-mono/files/fragment-mono-latin-400-normal.woff",
        "fallback_win": ["C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf"],
        "fallback_linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"],
    },
}


class FontManager:
    """Loads @fontsource WOFFs (or local fallback), measures hmtx widths, subsets per card."""

    def __init__(self) -> None:
        FONTS_DIR.mkdir(parents=True, exist_ok=True)
        self.font_paths: dict[str, Path] = {}
        self.ttfonts: dict[str, TTFont] = {}
        self.cmaps: dict[str, dict[int, str]] = {}
        self.using_fallback = False

        for key, spec in FONT_SPECS.items():
            path = self._resolve_font(key, spec)
            self.font_paths[key] = path
            tt = TTFont(str(path))
            self.ttfonts[key] = tt
            self.cmaps[key] = tt.getBestCmap() or {}

    def _resolve_font(self, key: str, spec: dict[str, Any]) -> Path:
        cached = FONTS_DIR / spec["filename"]
        if cached.exists() and cached.stat().st_size > 1000:
            return cached
        npm_path = ROOT_DIR / spec["npm_rel"]
        if npm_path.exists():
            return npm_path

        # Try downloading @fontsource WOFF (runs cleanly in GitHub Actions)
        try:
            req = urllib.request.Request(
                spec["url"],
                headers={"User-Agent": "profile-card-renderer/1.0"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            if len(data) > 1000:
                cached.write_bytes(data)
                return cached
        except Exception:
            pass

        # Offline fallback: convert local system TTF to WOFF in memory/scratch path
        self.using_fallback = True
        for candidate in spec["fallback_win"] + spec["fallback_linux"]:
            p = Path(candidate)
            if p.exists():
                return p
        raise FileNotFoundError(f"No font found for {key}")

    def measure_text(
        self,
        text: str,
        font_key: str,
        size_px: float,
        letter_spacing: float = 0.0,
    ) -> float:
        """Exact horizontal advance width using the font's hmtx table."""
        tt = self.ttfonts[font_key]
        cmap = self.cmaps[font_key]
        hmtx = tt["hmtx"]
        upm = tt["head"].unitsPerEm
        space_adv = hmtx[cmap.get(32, ".notdef")][0] if 32 in cmap else upm * 0.3

        total_units = 0.0
        for ch in text:
            gname = cmap.get(ord(ch))
            if gname and gname in hmtx.metrics:
                total_units += hmtx[gname][0]
            else:
                total_units += space_adv
        width = (total_units / upm) * size_px
        if len(text) > 1 and letter_spacing != 0.0:
            width += letter_spacing * (len(text) - 1)
        return width

    def fit_font_size(
        self,
        text: str,
        font_key: str,
        target_size: float,
        max_width: float,
        min_size: float = 12.0,
    ) -> float:
        size = target_size
        while size > min_size and self.measure_text(text, font_key, size) > max_width:
            size -= 1.0
        return size

    def wrap_text(
        self,
        text: str,
        font_key: str,
        size_px: float,
        max_width: float,
        max_lines: int = 3,
    ) -> list[str]:
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if self.measure_text(candidate, font_key, size_px) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
                if len(lines) == max_lines - 1:
                    break
        if current and len(lines) < max_lines:
            # Handle any remaining words if we hit max_lines early
            idx = sum(len(l.split()) for l in lines)
            rem = " ".join(words[idx:])
            if self.measure_text(rem, font_key, size_px) > max_width:
                while len(rem) > 4 and self.measure_text(rem + "…", font_key, size_px) > max_width:
                    rem = rem[:-1].rstrip()
                rem += "…"
            lines.append(rem)
        return lines

    def subset_css(self, used_chars: dict[str, set[str]]) -> str:
        """Subset each used font to exact characters and emit base64 WOFF @font-face CSS."""
        rules: list[str] = []
        for font_key, chars in used_chars.items():
            if not chars:
                continue
            spec = FONT_SPECS[font_key]
            text = "".join(sorted(chars | {" ", "·", "—", "…"}))
            options = ft_subset.Options()
            options.flavor = "woff"
            options.layout_features = ["*"]
            options.desubroutinize = True
            font = TTFont(str(self.font_paths[font_key]))
            subsetter = ft_subset.Subsetter(options=options)
            subsetter.populate(text=text)
            subsetter.subset(font)
            buf = io.BytesIO()
            font.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            rules.append(
                f"@font-face{{font-family:'{spec['family']}';font-weight:{spec['weight']};"
                f"font-style:normal;src:url(data:font/woff;base64,{b64}) format('woff');}}"
            )
        return "\n".join(rules)


# ---------------------------------------------------------------------------
# GitHub GraphQL + Achievements Scraper + Avatar Tile Sampler
# ---------------------------------------------------------------------------
GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        forkCount
        primaryLanguage { name }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
      }
    }
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE]) {
      totalCount
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 4,
    "FOURTH_QUARTILE": 5,
}


def compute_streaks(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute total, current streak, and longest streak with date ranges."""
    if not days:
        return {
            "total": 0,
            "total_range": "—",
            "current": 0,
            "current_range": "No active streak",
            "longest": 0,
            "longest_range": "—",
        }
    total = sum(d["count"] for d in days)
    total_range = f"{days[0]['date']} → {days[-1]['date']}"

    longest = 0
    longest_start = longest_end = days[0]["date"]
    run = 0
    run_start = days[0]["date"]
    for d in days:
        if d["count"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run > longest:
                longest = run
                longest_start = run_start
                longest_end = d["date"]
        else:
            run = 0

    # Current streak: allow today to be 0 if yesterday was active
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    current = 0
    curr_end = days[idx]["date"] if idx >= 0 else days[-1]["date"]
    curr_start = curr_end
    while idx >= 0 and days[idx]["count"] > 0:
        current += 1
        curr_start = days[idx]["date"]
        idx -= 1

    return {
        "total": total,
        "total_range": total_range,
        "current": current,
        "current_range": f"{curr_start} → {curr_end}" if current > 0 else "Ready to start",
        "longest": longest,
        "longest_range": f"{longest_start} → {longest_end}" if longest > 0 else "—",
    }


def make_fallback_avatar() -> Image.Image:
    """Create a rich warm-toned geometric portrait avatar when offline."""
    size = 240
    img = Image.new("RGB", (size, size), (18, 20, 24))
    draw = ImageDraw.Draw(img)
    # Warm radial glow backdrop
    for r in range(120, 0, -2):
        t = 1.0 - (r / 120.0)
        col = (
            int(24 + t * 185),
            int(22 + t * 92),
            int(26 + t * 38),
        )
        draw.ellipse([120 - r, 110 - r, 120 + r, 110 + r], fill=col)
    # Stylish minimalist silhouette + sage/butter accents
    draw.ellipse([78, 48, 162, 132], fill=(243, 238, 230))
    draw.pieslice([42, 136, 198, 270], 180, 360, fill=(255, 138, 61))
    draw.ellipse([96, 82, 108, 94], fill=(15, 16, 18))
    draw.ellipse([132, 82, 144, 94], fill=(15, 16, 18))
    draw.arc([104, 98, 136, 118], 15, 165, fill=(15, 16, 18), width=3)
    draw.ellipse([28, 28, 62, 62], fill=(143, 214, 148))
    draw.ellipse([180, 38, 206, 64], fill=(255, 212, 92))
    return img.filter(ImageFilter.GaussianBlur(radius=0.6))


def sample_avatar_tiles(img: Image.Image) -> tuple[str, list[dict[str, Any]]]:
    """Return base64 PNG data URI and ~450 circular mosaic tiles sampled via Pillow."""
    photo = img.convert("RGB").resize((240, 240), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    photo.save(buf, format="PNG", optimize=True)
    b64_photo = base64.b64encode(buf.getvalue()).decode("ascii")

    # 24x24 grid inside circle of radius 11.95 cells -> ~448-456 tiles
    grid_n = 24
    small = photo.resize((grid_n, grid_n), Image.Resampling.BOX)
    px = small.load()
    tiles: list[dict[str, Any]] = []
    rng = random.Random(42)
    center = (grid_n - 1) / 2.0
    radius_sq = (grid_n / 2.0) ** 2
    for gy in range(grid_n):
        for gx in range(grid_n):
            dx_c = gx - center
            dy_c = gy - center
            if dx_c * dx_c + dy_c * dy_c <= radius_sq:
                r, g, b = px[gx, gy]
                angle = math.atan2(dy_c, dx_c) + rng.uniform(-0.7, 0.7)
                dist = rng.uniform(70, 175)
                tiles.append({
                    "gx": gx,
                    "gy": gy,
                    "color": f"#{r:02X}{g:02X}{b:02X}",
                    "dx": round(math.cos(angle) * dist, 1),
                    "dy": round(math.sin(angle) * dist, 1),
                    "rot": round(rng.uniform(-160, 160), 1),
                    "delay": round((gx + gy) * 0.035 + rng.uniform(0, 0.45), 2),
                })
    return b64_photo, tiles


def build_sample_data(username: str) -> dict[str, Any]:
    """Deterministic clearly-labelled sample data when GITHUB_TOKEN/network unavailable."""
    today = dt.date(2026, 12, 15)
    # Start on Sunday 52 weeks ago -> 53*7 = 371 days
    start = today - dt.timedelta(days=52 * 7 + (today.weekday() + 1) % 7)
    rng = random.Random(2026)
    days: list[dict[str, Any]] = []
    cur = start
    while cur <= today:
        wave = math.sin((cur - start).days / 11.0) + 1.0
        if rng.random() < 0.24:
            cnt = 0
        else:
            cnt = int(max(1, round(rng.gammavariate(1.6, 1.8) + wave * 1.4)))
        if (cur - start).days == 268:
            cnt = 19  # clear realistic peak day
        if cnt == 0:
            lvl = 0
        elif cnt <= 2:
            lvl = 1
        elif cnt <= 5:
            lvl = 2
        elif cnt <= 9:
            lvl = 3
        elif cnt <= 13:
            lvl = 4
        else:
            lvl = 5
        days.append({"date": cur.isoformat(), "count": cnt, "level": lvl})
        cur += dt.timedelta(days=1)

    avatar_b64, avatar_tiles = sample_avatar_tiles(make_fallback_avatar())
    return {
        "is_sample": True,
        "username": username,
        "followers": 42,
        "stars": 86,
        "repos": 24,
        "contributed_to": 7,
        "commits": 612,
        "prs": 38,
        "issues": 19,
        "years": 3,
        "days": days,
        "streaks": compute_streaks(days),
        "languages": [
            {"name": "Python", "pct": 48.2, "color": TANGERINE},
            {"name": "Java", "pct": 21.4, "color": BUTTER},
            {"name": "TypeScript", "pct": 14.8, "color": SAGE},
            {"name": "JavaScript", "pct": 9.1, "color": BLUSH},
            {"name": "HTML / CSS", "pct": 6.5, "color": "#D49B6A"},
        ],
        "achievements": [
            {"slug": "pull-shark", "name": "Pull Shark", "tier": "x2", "earned": True},
            {"slug": "quickdraw", "name": "Quickdraw", "tier": "", "earned": True},
            {"slug": "yolo", "name": "YOLO", "tier": "", "earned": True},
            {"slug": "starstruck", "name": "Starstruck", "tier": "x2", "earned": True},
            {"slug": "pair-extraordinaire", "name": "Pair Extraordinaire", "tier": "", "earned": True},
            {"slug": "galaxy-brain", "name": "Galaxy Brain", "tier": "", "earned": False},
        ],
        "repo_meta": {},
        "avatar_b64": avatar_b64,
        "avatar_tiles": avatar_tiles,
    }


def scrape_achievements(username: str) -> list[dict[str, Any]]:
    """Scrape github.com/USERNAME?tab=achievements for earned badges & x2/x3 tiers."""
    url = f"https://github.com/{username}?tab=achievements"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        body = resp.read().decode("utf-8", errors="ignore")

    results: list[dict[str, Any]] = []
    # Match achievement cards or alt texts + nearby tier badge (x2, x3, x4)
    pattern = re.compile(
        r'alt="Achievement:\s*([^"]+)"(?s:.{0,500}?)(?:achievement-tier-label[^>]*>\s*(x\d+)|</a>)',
        re.IGNORECASE,
    )
    seen: set[str] = set()
    for m in pattern.finditer(body):
        name = html.unescape(m.group(1)).strip()
        tier = (m.group(2) or "").strip()
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if name and slug not in seen:
            seen.add(slug)
            results.append({"slug": slug, "name": name, "tier": tier, "earned": True})
    return results


def fetch_github_data(username: str) -> dict[str, Any]:
    """Fetch live data from GitHub GraphQL API, achievements page, and avatar."""
    if not GITHUB_TOKEN:
        return build_sample_data(username)

    try:
        payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=payload,
            headers={
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "Content-Type": "application/json",
                "User-Agent": "profile-card-renderer/1.0",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        user = raw["data"]["user"]
        if not user:
            return build_sample_data(username)

        created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
        years = max(1, round((dt.datetime.now(dt.timezone.utc) - created).days / 365.25, 1))
        repos_nodes = user["repositories"]["nodes"] or []
        stars = sum(n.get("stargazerCount", 0) for n in repos_nodes)

        lang_bytes: dict[str, int] = {}
        repo_meta: dict[str, dict[str, Any]] = {}
        for n in repos_nodes:
            repo_meta[n["name"].lower()] = {
                "name": n["name"],
                "description": n.get("description") or "",
                "url": n.get("url") or "",
                "stars": n.get("stargazerCount", 0),
                "lang": (n.get("primaryLanguage") or {}).get("name", ""),
            }
            for edge in (n.get("languages") or {}).get("edges") or []:
                lname = edge["node"]["name"]
                lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]

        total_bytes = sum(lang_bytes.values()) or 1
        sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
        palette = [TANGERINE, BUTTER, SAGE, BLUSH, "#D49B6A"]
        languages = [
            {
                "name": lname,
                "pct": round((sz / total_bytes) * 100.0, 1),
                "color": palette[i],
            }
            for i, (lname, sz) in enumerate(sorted_langs[:4])
        ]
        if len(sorted_langs) > 4:
            other_pct = round(sum(sz for _, sz in sorted_langs[4:]) / total_bytes * 100.0, 1)
            if other_pct > 0.1:
                languages.append({"name": "Other", "pct": other_pct, "color": palette[4]})
        if not languages:
            languages = build_sample_data(username)["languages"]

        cal = user["contributionsCollection"]["contributionCalendar"]
        days: list[dict[str, Any]] = []
        for wk in cal["weeks"]:
            for d in wk["contributionDays"]:
                cnt = d["contributionCount"]
                lvl = LEVEL_MAP.get(d["contributionLevel"], 0)
                if cnt > 12 and lvl == 4:
                    lvl = 5
                days.append({"date": d["date"], "count": cnt, "level": lvl})

        cc = user["contributionsCollection"]
        commits = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        prs = cc["totalPullRequestContributions"]
        issues = cc["totalIssueContributions"]

        # Fetch avatar
        avatar_b64, avatar_tiles = sample_avatar_tiles(make_fallback_avatar())
        try:
            av_req = urllib.request.Request(
                f"https://avatars.githubusercontent.com/{username}?size=460",
                headers={"User-Agent": "profile-card-renderer/1.0"},
            )
            with urllib.request.urlopen(av_req, timeout=15) as av_resp:
                av_img = Image.open(io.BytesIO(av_resp.read()))
                avatar_b64, avatar_tiles = sample_avatar_tiles(av_img)
        except Exception:
            pass

        # Scrape achievements
        achievements = []
        try:
            achievements = scrape_achievements(username)
        except Exception:
            pass
        if not achievements:
            achievements = build_sample_data(username)["achievements"]

        return {
            "is_sample": False,
            "username": username,
            "followers": user["followers"]["totalCount"],
            "stars": stars,
            "repos": user["repositories"]["totalCount"],
            "contributed_to": user["repositoriesContributedTo"]["totalCount"],
            "commits": commits,
            "prs": prs,
            "issues": issues,
            "years": years,
            "days": days,
            "streaks": compute_streaks(days),
            "languages": languages,
            "achievements": achievements,
            "repo_meta": repo_meta,
            "avatar_b64": avatar_b64,
            "avatar_tiles": avatar_tiles,
        }
    except Exception as exc:
        print(f"[warn] GitHub live fetch failed ({exc}); using sample data.")
        return build_sample_data(username)


# ---------------------------------------------------------------------------
# SVG Builder Utility (tracks used chars per font & validates XML)
# ---------------------------------------------------------------------------
class SVGCanvas:
    """Composable SVG builder with character tracking for exact fontTools subsetting."""

    def __init__(self, width: int, height: int, fonts: FontManager) -> None:
        self.w = width
        self.h = height
        self.fonts = fonts
        self.defs: list[str] = []
        self.styles: list[str] = []
        self.body: list[str] = []
        self.used_chars: dict[str, set[str]] = {k: set() for k in FONT_SPECS}

    def track(self, text: str, font_key: str) -> None:
        self.used_chars[font_key].update(text)

    def text(
        self,
        x: float,
        y: float,
        content: str,
        font_key: str = "bricolage_500",
        size: float = 15,
        fill: str = TEXT,
        anchor: str = "start",
        cls: str = "",
        extra: str = "",
    ) -> str:
        self.track(content, font_key)
        spec = FONT_SPECS[font_key]
        cls_attr = f' class="{esc(cls)}"' if cls else ""
        ex_attr = f" {extra}" if extra else ""
        fam = spec["family"]
        wt = spec["weight"]
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{esc(fill)}" text-anchor="{anchor}" '
            f'font-family="\x27{fam}\x27, sans-serif" font-weight="{wt}" '
            f'font-size="{size:.1f}px"{cls_attr}{ex_attr}>{esc(content)}</text>'
        )

    def add_card_frame(self, rx: int = 18) -> None:
        self.body.append(
            f'<rect x="0.5" y="0.5" width="{self.w - 1}" height="{self.h - 1}" '
            f'rx="{rx}" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
        )

    def render(self) -> str:
        font_css = self.fonts.subset_css(self.used_chars)
        reduced_css = (
            "@media (prefers-reduced-motion: reduce){"
            "*{animation:none !important;transition:none !important;}}"
        )
        style_block = "\n".join([font_css] + ([] if STATIC else self.styles) + [reduced_css])
        defs_block = "\n".join(self.defs)
        body_block = "\n".join(self.body)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
            f'role="img" aria-label="GitHub Profile Card">\n'
            f'<defs>\n{defs_block}\n<style>\n{style_block}\n</style>\n</defs>\n'
            f'{body_block}\n</svg>\n'
        )
        # Strict XML validation to ensure every & is escaped and tags match
        ET.fromstring(svg)
        return svg


def icon_svg(
    icons: dict[str, Any],
    slug: str,
    cx: float,
    cy: float,
    size: float,
    fill: str,
    opacity: float = 1.0,
) -> str:
    """Render a 24x24 simple-icons path centered at (cx, cy) scaled to size."""
    entry = icons.get(slug) or icons["code"]
    scale = size / 24.0
    tx = cx - size / 2.0
    ty = cy - size / 2.0
    op = f' opacity="{opacity:.2f}"' if opacity < 1.0 else ""
    return (
        f'<g transform="translate({tx:.2f},{ty:.2f}) scale({scale:.4f})"{op}>'
        f'<path d="{esc(entry["path"])}" fill="{esc(fill)}"/></g>'
    )


def sample_badge(c: SVGCanvas, data: dict[str, Any], x: float, y: float) -> str:
    if not data.get("is_sample"):
        return ""
    label = "SAMPLE DATA · SET GITHUB_TOKEN FOR LIVE STATS"
    w = c.fonts.measure_text(label, "fragment_400", 10.0) + 16
    return (
        f'<g transform="translate({x - w:.1f},{y:.1f})">'
        f'<rect width="{w:.1f}" height="20" rx="10" fill="{BG_ALT}" stroke="{BORDER}"/>'
        f'{c.text(w / 2, 13.5, label, "fragment_400", 10.0, MUTED, anchor="middle")}</g>'
    )


# ---------------------------------------------------------------------------
# Card 01: Header
# ---------------------------------------------------------------------------
def build_card_01(fonts: FontManager, icons: dict[str, Any], data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 440, fonts)
    c.add_card_frame()

    cx, cy = 216, 220
    av_r = 92

    c.defs.append(f"""
    <linearGradient id="ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}"/>
      <stop offset="50%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="{SAGE}"/>
    </linearGradient>
    <linearGradient id="scan-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{TEXT}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{BUTTER}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{TEXT}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="avatar-clip"><circle cx="{cx}" cy="{cy}" r="{av_r}"/></clipPath>
    <radialGradient id="hdr-glow" cx="20%" cy="50%" r="45%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    """)

    c.styles.append("""
    @keyframes spin-slow { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes orbit-cw { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes orbit-ccw { from { transform: rotate(0deg); } to { transform: rotate(-360deg); } }
    @keyframes tile-loop {
      0%, 6% { transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.35); opacity: 0; }
      20%, 68% { transform: translate(0px, 0px) rotate(0deg) scale(1); opacity: 1; }
      84%, 100% { transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.35); opacity: 0; }
    }
    @keyframes photo-fade {
      0%, 22% { opacity: 0; }
      30%, 64% { opacity: 1; }
      72%, 100% { opacity: 0; }
    }
    @keyframes scan-sweep {
      0%, 34% { transform: translateX(-220px); opacity: 0; }
      38% { opacity: 0.9; }
      52% { transform: translateX(220px); opacity: 0.9; }
      56%, 100% { transform: translateX(220px); opacity: 0; }
    }
    @keyframes pulse-dot { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.45; transform: scale(0.8); } }
    @keyframes blink-cursor { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0; } }
    .ring-spin { transform-origin: 216px 220px; animation: spin-slow 12s linear infinite; }
    .orbit-ring { transform-origin: 216px 220px; animation: orbit-cw 36s linear infinite; }
    .orbit-upright { animation: orbit-ccw 36s linear infinite; }
    .tile { transform-box: fill-box; transform-origin: center; animation: tile-loop 14s cubic-bezier(.22,.8,.32,1) infinite; animation-delay: var(--d); }
    .av-photo { animation: photo-fade 14s ease-in-out infinite; }
    .av-scan { animation: scan-sweep 14s ease-in-out infinite; }
    .status-dot { transform-box: fill-box; transform-origin: center; animation: pulse-dot 2.2s ease-in-out infinite; }
    .cursor-blink { animation: blink-cursor 0.9s step-end infinite; }
    """)

    c.body.append(f'<rect x="1" y="1" width="1278" height="438" rx="18" fill="url(#hdr-glow)"/>')

    # 52 weekly radial heat bars
    days = data["days"]
    weeks_bars: list[int] = []
    for w in range(52):
        chunk = days[w * 7:(w + 1) * 7]
        total_w = sum(d["count"] for d in chunk) if chunk else 0
        weeks_bars.append(total_w)
    max_w = max(weeks_bars) or 1
    bar_svg: list[str] = []
    for i, val in enumerate(weeks_bars):
        ang = math.radians(-90 + i * (360.0 / 52.0))
        norm = val / max_w
        h_len = 8 + norm * 24
        lvl = min(5, int(norm * 5.99)) if val > 0 else 0
        r1, r2 = 114, 114 + h_len
        x1, y1 = cx + math.cos(ang) * r1, cy + math.sin(ang) * r1
        x2, y2 = cx + math.cos(ang) * r2, cy + math.sin(ang) * r2
        bar_svg.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{HEAT_COLORS[lvl]}" stroke-width="3.6" stroke-linecap="round"/>'
        )
    c.body.append("<g>" + "\n".join(bar_svg) + "</g>")

    # Dashed orbit circle + 8 orbiting tech logos
    orbit_r = 166
    c.body.append(
        f'<circle cx="{cx}" cy="{cy}" r="{orbit_r}" fill="none" stroke="{BORDER}" '
        f'stroke-width="1.5" stroke-dasharray="5 7"/>'
    )
    orbit_tools = ["python", "pytorch", "react", "fastapi", "spring", "docker", "kalilinux", "wireshark"]
    orbit_nodes: list[str] = []
    for idx, slug in enumerate(orbit_tools):
        ang = math.radians(idx * 45 - 90)
        ox = cx + math.cos(ang) * orbit_r
        oy = cy + math.sin(ang) * orbit_r
        col = darken_if_light(icons[slug]["hex"], 0.55, 0.52)
        orbit_nodes.append(
            f'<g transform="translate({ox:.1f},{oy:.1f})">'
            f'<g class="orbit-upright">'
            f'<circle cx="0" cy="0" r="17" fill="#F3EEE6" stroke="{BORDER}" stroke-width="1.5"/>'
            f'{icon_svg(icons, slug, 0, 0, 19, col)}'
            f'</g></g>'
        )
    c.body.append('<g class="orbit-ring">' + "\n".join(orbit_nodes) + "</g>")

    # Spinning gradient ring
    c.body.append(
        f'<circle cx="{cx}" cy="{cy}" r="103" fill="none" stroke="url(#ring-grad)" '
        f'stroke-width="4" stroke-dasharray="520 130" stroke-linecap="round" class="ring-spin"/>'
    )

    # Avatar mosaic (~450 color tiles) + real photo cross-fade + light scan sweep
    c.body.append(f'<circle cx="{cx}" cy="{cy}" r="{av_r}" fill="{BG_ALT}"/>')
    tile_size = (av_r * 2) / 24.0
    x0, y0 = cx - av_r, cy - av_r
    tile_rects: list[str] = []
    if not STATIC:
        for t in data["avatar_tiles"]:
            tx = x0 + t["gx"] * tile_size
            ty = y0 + t["gy"] * tile_size
            style_attr = (
                f'style="--dx:{t["dx"]}px;--dy:{t["dy"]}px;'
                f'--r:{t["rot"]}deg;--d:{t["delay"]}s"'
            )
            tile_rects.append(
                f'<rect class="tile" x="{tx:.1f}" y="{ty:.1f}" '
                f'width="{tile_size + 0.4:.1f}" height="{tile_size + 0.4:.1f}" '
                f'rx="1.2" fill="{t["color"]}" {style_attr}/>'
            )
    photo_cls = "" if STATIC else ' class="av-photo"'
    scan_el = (
        ""
        if STATIC
        else f'<rect x="{cx - 35}" y="{cy - av_r}" width="70" height="{av_r * 2}" '
        f'fill="url(#scan-grad)" transform="skewX(-18)" class="av-scan"/>'
    )
    c.body.append(
        f'<g clip-path="url(#avatar-clip)">'
        + "\n".join(tile_rects)
        + f'<image href="data:image/png;base64,{data["avatar_b64"]}" x="{x0}" y="{y0}" '
        f'width="{av_r * 2}" height="{av_r * 2}" preserveAspectRatio="xMidYMid slice"{photo_cls}/>'
        + scan_el
        + "</g>"
    )

    # Status bubble
    st_text = PROFILE["status"]
    st_w = c.fonts.measure_text(st_text, "fragment_400", 11.5) + 32
    st_x, st_y = cx + 22, cy + 84
    c.body.append(
        f'<g transform="translate({st_x},{st_y})">'
        f'<rect width="{st_w:.1f}" height="26" rx="13" fill="{BG_ALT}" stroke="{BORDER}" stroke-width="1.2"/>'
        f'<circle cx="14" cy="13" r="4.2" fill="{SAGE}" class="status-dot"/>'
        f'{c.text(24, 17, st_text, "fragment_400", 11.5, TEXT)}</g>'
    )

    # Right column
    rx_start = 436
    max_right_w = 1236 - rx_start
    c.body.append(c.text(rx_start, 68, "~/github $ whoami", "fragment_400", 14.5, SAGE))
    c.body.append(sample_badge(c, data, 1244, 48))

    name_size = c.fonts.fit_font_size(PROFILE["name"], "bricolage_800", 70.0, max_right_w, min_size=52.0)
    c.body.append(c.text(rx_start, 142, PROFILE["name"], "bricolage_800", name_size, TEXT))

    # Monospace typewriter cycling 4 roles with tangerine block cursor
    roles = PROFILE["roles"]
    type_y = 186
    prefix = "> "
    prefix_w = c.fonts.measure_text(prefix, "fragment_400", 20.0)
    c.body.append(c.text(rx_start, type_y, prefix, "fragment_400", 20.0, TANGERINE))

    if STATIC:
        role0 = roles[0]
        rw = c.fonts.measure_text(role0, "fragment_400", 20.0)
        c.body.append(c.text(rx_start + prefix_w, type_y, role0, "fragment_400", 20.0, BUTTER))
        c.body.append(f'<rect x="{rx_start + prefix_w + rw + 4:.1f}" y="{type_y - 16}" width="11" height="20" rx="2" fill="{TANGERINE}"/>')
    else:
        total_loop = 16.0
        for idx, role in enumerate(roles):
            rw = c.fonts.measure_text(role, "fragment_400", 20.0)
            steps = max(8, len(role))
            t0 = idx * 25.0
            t_in = t0 + 1.0
            t_full = t0 + 9.0
            t_hold = t0 + 21.0
            t_out = t0 + 24.0
            c.defs.append(f'<clipPath id="role-clip-{idx}"><rect x="0" y="{type_y - 24}" width="{rw + 4:.1f}" height="32"/></clipPath>')
            c.styles.append(f"""
            @keyframes role-vis-{idx} {{
              0%, {t0:.1f}% {{ opacity: 0; }}
              {t_in:.1f}%, {t_hold:.1f}% {{ opacity: 1; }}
              {t_out:.1f}%, 100% {{ opacity: 0; }}
            }}
            @keyframes role-type-{idx} {{
              0%, {t0:.1f}% {{ clip-path: inset(0 {rw + 6:.1f}px 0 0); }}
              {t_full:.1f}%, {t_hold:.1f}% {{ clip-path: inset(0 0px 0 0); }}
              {t_out:.1f}%, 100% {{ clip-path: inset(0 {rw + 6:.1f}px 0 0); }}
            }}
            @keyframes cursor-move-{idx} {{
              0%, {t0:.1f}% {{ transform: translateX(0px); }}
              {t_full:.1f}%, {t_hold:.1f}% {{ transform: translateX({rw + 4:.1f}px); }}
              {t_out:.1f}%, 100% {{ transform: translateX(0px); }}
            }}
            .role-g-{idx} {{ animation: role-vis-{idx} {total_loop}s linear infinite; }}
            .role-txt-{idx} {{ animation: role-type-{idx} {total_loop}s steps({steps}, end) infinite; }}
            .role-cur-{idx} {{ animation: cursor-move-{idx} {total_loop}s steps({steps}, end) infinite; }}
            """)
            c.body.append(
                f'<g class="role-g-{idx}" transform="translate({rx_start + prefix_w:.1f},0)">'
                f'<g class="role-txt-{idx}">{c.text(0, type_y, role, "fragment_400", 20.0, BUTTER)}</g>'
                f'<g class="role-cur-{idx}">'
                f'<rect x="0" y="{type_y - 16}" width="11" height="20" rx="2" fill="{TANGERINE}" class="cursor-blink"/>'
                f'</g></g>'
            )

    # Location, College, Learning lines with small drawn icons
    info_lines = [
        (
            f'<path d="M8 1.5a4.5 4.5 0 00-4.5 4.5c0 3.4 4.5 8.5 4.5 8.5s4.5-5.1 4.5-8.5A4.5 4.5 0 008 1.5zm0 6.2a1.7 1.7 0 110-3.4 1.7 1.7 0 010 3.4z" fill="{TANGERINE}"/>',
            PROFILE["location"],
            230,
        ),
        (
            f'<path d="M8 2L1 5.5 8 9l7-3.5L8 2zM3.5 7.7v3.6C3.5 12.8 5.5 14 8 14s4.5-1.2 4.5-2.7V7.7L8 10 3.5 7.7z" fill="{BUTTER}"/>',
            PROFILE["college"],
            262,
        ),
        (
            f'<path d="M8 1.5l1.6 3.7 3.9.5-2.9 2.7.7 3.9L8 10.4 4.7 12.3l.7-3.9L2.5 5.7l3.9-.5L8 1.5z" fill="{SAGE}"/>',
            f'Learning: {PROFILE["learning"]}',
            294,
        ),
    ]
    for path_svg, line_txt, ly in info_lines:
        c.body.append(f'<g transform="translate({rx_start},{ly - 13})">{path_svg}</g>')
        c.body.append(c.text(rx_start + 26, ly, line_txt, "bricolage_500", 15.5, TEXT))

    # 4 KPI pills: Followers, Stars, Repos, Yearly Contributions
    kpis = [
        ("FOLLOWERS", str(data["followers"]), TANGERINE),
        ("STARS", str(data["stars"]), BUTTER),
        ("REPOS", str(data["repos"]), SAGE),
        ("YEARLY CONTRIBS", f'{data["streaks"]["total"]:,}', BLUSH),
    ]
    kx = rx_start
    ky = 336
    kw = 186
    kgap = 14
    for label, val, col in kpis:
        c.body.append(
            f'<g transform="translate({kx},{ky})">'
            f'<rect width="{kw}" height="64" rx="12" fill="{BG_ALT}" stroke="{BORDER}"/>'
            f'<rect x="0" y="14" width="3.5" height="36" rx="1.8" fill="{col}"/>'
            f'{c.text(16, 25, label, "fragment_400", 10.5, MUTED)}'
            f'{c.text(16, 51, val, "bricolage_800", 24.0, TEXT)}</g>'
        )
        kx += kw + kgap

    return c.render()


# ---------------------------------------------------------------------------
# Card 02: About (Chat App)
# ---------------------------------------------------------------------------
def build_card_02(fonts: FontManager, icons: dict[str, Any], data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 580, fonts)
    c.add_card_frame()

    c.defs.append(f'<clipPath id="chat-av-clip"><circle cx="52" cy="40" r="18"/></clipPath>')
    c.styles.append("""
    @keyframes online-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
    @keyframes dot-bounce { 0%, 60%, 100% { transform: translateY(0); opacity: 0.4; } 30% { transform: translateY(-4px); opacity: 1; } }
    .online-dot { animation: online-pulse 2s ease-in-out infinite; }
    .tdot-1 { animation: dot-bounce 0.9s infinite 0s; }
    .tdot-2 { animation: dot-bounce 0.9s infinite 0.15s; }
    .tdot-3 { animation: dot-bounce 0.9s infinite 0.3s; }
    """)

    # Header bar
    c.body.append(
        f'<rect x="1" y="1" width="1278" height="78" rx="18" fill="{BG_ALT}"/>'
        f'<rect x="1" y="60" width="1278" height="20" fill="{BG_ALT}"/>'
        f'<line x1="1" y1="80" x2="1279" y2="80" stroke="{BORDER}"/>'
        f'<g clip-path="url(#chat-av-clip)">'
        f'<image href="data:image/png;base64,{data["avatar_b64"]}" x="34" y="22" width="36" height="36"/></g>'
        f'<circle cx="65" cy="52" r="5" fill="{SAGE}" stroke="{BG_ALT}" stroke-width="2" class="online-dot"/>'
        f'{c.text(84, 37, PROFILE["name"], "bricolage_700", 17.0, TEXT)}'
        f'{c.text(84, 56, "online · usually replies in a commit", "fragment_400", 12.0, SAGE)}'
        f'{c.text(1240, 46, "CHAT · ABOUT ME", "fragment_400", 12.0, MUTED, anchor="end")}'
    )

    chat = PROFILE["about_chat"]
    y_cursor = 100.0
    row_step = 58.0
    loop = 22.0

    for idx, (side, msg) in enumerate(chat):
        is_right = side == "a"
        font_key = "bricolage_500"
        pad_x = 18.0
        txt_w = c.fonts.measure_text(msg, font_key, 14.5)
        bw = min(820.0, txt_w + pad_x * 2)
        bh = 42.0
        bx = (1240.0 - bw) if is_right else 40.0
        by = y_cursor
        fill = TANGERINE if is_right else "#1C1E22"
        txt_col = BG if is_right else TEXT
        stroke = "none" if is_right else BORDER

        # Typing indicator timing before bubble pops in on 22s loop
        t_type_start = idx * 10.5
        t_type_end = t_type_start + 4.5
        t_msg_in = t_type_end + 0.5
        t_hold = 91.0
        t_reset = 96.0

        if not STATIC:
            c.styles.append(f"""
            @keyframes typ-{idx} {{
              0%, {max(0, t_type_start - 0.5):.1f}% {{ opacity: 0; transform: scale(0.92); }}
              {t_type_start:.1f}%, {t_type_end:.1f}% {{ opacity: 1; transform: scale(1); }}
              {t_msg_in:.1f}%, 100% {{ opacity: 0; transform: scale(0.92); }}
            }}
            @keyframes msg-{idx} {{
              0%, {t_type_end:.1f}% {{ opacity: 0; transform: translateY(8px); }}
              {t_msg_in + 1.5:.1f}%, {t_hold:.1f}% {{ opacity: 1; transform: translateY(0); }}
              {t_reset:.1f}%, 100% {{ opacity: 0; transform: translateY(-4px); }}
            }}
            .typ-{idx} {{ transform-box: fill-box; transform-origin: center; animation: typ-{idx} {loop}s ease-in-out infinite; }}
            .msg-{idx} {{ animation: msg-{idx} {loop}s ease-out infinite; }}
            """)

            tx_ind = (1240.0 - 66.0) if is_right else 40.0
            ind_fill = TANGERINE if is_right else "#1C1E22"
            dot_fill = BG if is_right else MUTED
            c.body.append(
                f'<g class="typ-{idx}" transform="translate({tx_ind:.1f},{by + 4:.1f})">'
                f'<rect width="66" height="34" rx="17" fill="{ind_fill}" stroke="{stroke}"/>'
                f'<circle cx="21" cy="17" r="3.5" fill="{dot_fill}" class="tdot-1"/>'
                f'<circle cx="33" cy="17" r="3.5" fill="{dot_fill}" class="tdot-2"/>'
                f'<circle cx="45" cy="17" r="3.5" fill="{dot_fill}" class="tdot-3"/>'
                f'</g>'
            )

        msg_cls = "" if STATIC else f' class="msg-{idx}"'
        c.body.append(
            f'<g{msg_cls}>'
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="18" '
            f'fill="{fill}" stroke="{stroke}"/>'
            f'{c.text(bx + pad_x, by + 26, msg, font_key, 14.5, txt_col)}'
            f'</g>'
        )
        y_cursor += row_step

    return c.render()


# ---------------------------------------------------------------------------
# Card 03: Tech Stack (36 tools on 3 tilted 3D orbital rings)
# ---------------------------------------------------------------------------
def build_card_03(fonts: FontManager, icons: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 520, fonts)
    c.add_card_frame()

    c.defs.append(f"""
    <radialGradient id="cream-ball" cx="34%" cy="28%" r="68%">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="55%" stop-color="#F3EEE6"/>
      <stop offset="88%" stop-color="#CFC6B8"/>
      <stop offset="100%" stop-color="#B7AD9E"/>
    </radialGradient>
    <filter id="ball-shadow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="5" stdDeviation="4" flood-color="#000000" flood-opacity="0.55"/>
    </filter>
    <clipPath id="ring-back-clip"><rect x="-240" y="-140" width="480" height="140"/></clipPath>
    <clipPath id="ring-front-clip"><rect x="-240" y="0" width="480" height="140"/></clipPath>
    """)

    c.body.append(
        f'{c.text(40, 44, "TECH STACK ORBIT", "bricolage_800", 24.0, TEXT)}'
        f'{c.text(40, 68, "36 tools across 3 tilted 3D rings · glossy cream spheres with brand glyphs", "fragment_400", 12.5, MUTED)}'
    )

    ring_centers = [225, 640, 1055]
    ring_cy = 305
    rx, ry = 164, 62
    n_samples = 24
    dur = 18.0

    for r_idx, ring in enumerate(PROFILE["tech_rings"]):
        rcx = ring_centers[r_idx]
        tilt = ring["tilt"]
        rcol = ring["color"]
        direction = ring["dir"]

        # Coloured mono ring title above each ring
        c.body.append(c.text(rcx, 128, ring["title"], "fragment_400", 14.0, rcol, anchor="middle"))

        # Precompute 3D orbit keyframe points
        tools = ring["tools"]
        back_balls: list[str] = []
        front_balls: list[str] = []

        for t_idx, slug in enumerate(tools):
            phase = (t_idx / len(tools)) * 2 * math.pi
            # Sample closed loop around ellipse
            trans_vals: list[str] = []
            scale_vals: list[str] = []
            op_vals: list[str] = []
            key_times: list[str] = []

            for s in range(n_samples + 1):
                u = s / n_samples
                theta = phase + direction * u * 2 * math.pi
                px = rx * math.cos(theta)
                py = ry * math.sin(theta)
                # Depth factor: sin(theta) = -1 at back, +1 at front
                depth = (math.sin(theta) + 1.0) / 2.0
                sc = 0.66 + depth * 0.52
                op = 0.46 + depth * 0.54
                trans_vals.append(f"{px:.1f} {py:.1f}")
                scale_vals.append(f"{sc:.2f}")
                op_vals.append(f"{op:.2f}")
                key_times.append(f"{u:.3f}")

            # Static settled position
            s_theta = phase
            sx = rx * math.cos(s_theta)
            sy = ry * math.sin(s_theta)
            s_depth = (math.sin(s_theta) + 1.0) / 2.0
            s_sc = 0.66 + s_depth * 0.52
            s_op = 0.46 + s_depth * 0.54

            icon_hex = darken_if_light(icons[slug]["hex"], threshold=0.52, factor=0.45)
            ball_inner = (
                f'<g transform="rotate({-tilt})" filter="url(#ball-shadow)">'
                f'<circle cx="0" cy="0" r="20" fill="url(#cream-ball)"/>'
                f'<circle cx="0" cy="0" r="19.5" fill="none" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="0.9"/>'
                f'<ellipse cx="-6" cy="-8" rx="7" ry="3.5" transform="rotate(-25)" fill="#FFFFFF" fill-opacity="0.65"/>'
                f'{icon_svg(icons, slug, 0, 0, 21, icon_hex)}'
                f'</g>'
            )

            if STATIC:
                node = (
                    f'<g transform="translate({sx:.1f},{sy:.1f}) scale({s_sc:.2f})" '
                    f'opacity="{s_op:.2f}">{ball_inner}</g>'
                )
            else:
                kt = ";".join(key_times)
                node = (
                    f'<g opacity="{s_op:.2f}">'
                    f'<animate attributeName="opacity" values="{";".join(op_vals)}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<animateTransform attributeName="transform" type="translate" values="{";".join(trans_vals)}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<animateTransform attributeName="transform" type="scale" additive="sum" values="{";".join(scale_vals)}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'{ball_inner}</g>'
                )

            back_balls.append(node)
            front_balls.append(node)

        c.defs.append(
            f'<radialGradient id="core-glow-{r_idx}" cx="50%" cy="50%" r="50%">'
            f'<stop offset="0%" stop-color="{rcol}" stop-opacity="0.28"/>'
            f'<stop offset="100%" stop-color="{BG}" stop-opacity="0"/></radialGradient>'
        )

        # Layer order: back orbit arc -> back-clipped balls -> center core -> front orbit arc -> front-clipped balls
        c.body.append(
            f'<g transform="translate({rcx},{ring_cy}) rotate({tilt})">'
            f'<path d="M {-rx},0 A {rx},{ry} 0 0,1 {rx},0" fill="none" stroke="{BORDER}" stroke-width="1.5" stroke-dasharray="4 5"/>'
            f'<g clip-path="url(#ring-back-clip)">' + "\n".join(back_balls) + '</g>'
            f'<g transform="rotate({-tilt})">'
            f'<circle cx="0" cy="0" r="64" fill="url(#core-glow-{r_idx})"/>'
            f'<rect x="-52" y="-18" width="104" height="36" rx="18" fill="{BG_ALT}" stroke="{rcol}" stroke-width="1.5"/>'
            f'{c.text(0, 5, ring["core"], "fragment_400", 12.0, rcol, anchor="middle")}'
            f'</g>'
            f'<path d="M {-rx},0 A {rx},{ry} 0 0,0 {rx},0" fill="none" stroke="{rcol}" stroke-opacity="0.45" stroke-width="1.8"/>'
            f'<g clip-path="url(#ring-front-clip)">' + "\n".join(front_balls) + '</g>'
            f'</g>'
        )

    return c.render()


# ---------------------------------------------------------------------------
# Card 04a: GitHub Stats (Isometric 3D Bars + Flipping Gold Rank Coin)
# ---------------------------------------------------------------------------
def compute_rank(data: dict[str, Any]) -> str:
    score = (
        data["commits"] * 0.08
        + data["prs"] * 1.4
        + data["issues"] * 0.8
        + data["stars"] * 1.6
        + data["followers"] * 0.9
    )
    if score >= 240:
        return "S"
    if score >= 170:
        return "A+"
    if score >= 115:
        return "A"
    if score >= 75:
        return "A-"
    if score >= 45:
        return "B+"
    return "B"


def build_card_04a(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(630, 380, fonts)
    c.add_card_frame()

    c.defs.append(f"""
    <radialGradient id="gold-coin" cx="35%" cy="30%" r="70%">
      <stop offset="0%" stop-color="#FFF4C2"/>
      <stop offset="45%" stop-color="{BUTTER}"/>
      <stop offset="82%" stop-color="#C88A1E"/>
      <stop offset="100%" stop-color="#7D5109"/>
    </radialGradient>
    <linearGradient id="gold-rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFF7D6"/>
      <stop offset="50%" stop-color="#D49422"/>
      <stop offset="100%" stop-color="#6B4306"/>
    </linearGradient>
    """)

    c.styles.append("""
    @keyframes coin-flip {
      0%, 72% { transform: scaleX(1); }
      82% { transform: scaleX(0.06); }
      92%, 100% { transform: scaleX(1); }
    }
    .rank-coin { transform-box: fill-box; transform-origin: center; animation: coin-flip 6s ease-in-out infinite; }
    """)

    c.body.append(
        f'{c.text(30, 42, "GITHUB STATS", "bricolage_800", 22.0, TEXT)}'
        f'{c.text(30, 64, "log-scaled isometric metrics", "fragment_400", 12.0, MUTED)}'
    )

    metrics = [
        ("Commits", data["commits"], TANGERINE),
        ("PRs", data["prs"], BUTTER),
        ("Issues", data["issues"], SAGE),
        ("Stars", data["stars"], BLUSH),
        ("Contrib", data["contributed_to"], "#D49B6A"),
    ]

    floor_y = 304.0
    # Draw subtle isometric floor grid
    for gx in range(36, 396, 36):
        c.body.append(f'<line x1="{gx}" y1="{floor_y + 12}" x2="{gx + 34}" y2="{floor_y - 16}" stroke="{BORDER}" stroke-width="0.9"/>')
    c.body.append(f'<line x1="34" y1="{floor_y + 12}" x2="394" y2="{floor_y + 12}" stroke="{BORDER}" stroke-width="1.2"/>')

    bar_w = 24.0
    iso_dx = 16.0
    iso_dy = -10.0
    max_h = 175.0
    log_max = max(math.log1p(v) for _, v, _ in metrics) or 1.0

    for i, (label, val, col) in enumerate(metrics):
        bx = 48.0 + i * 70.0
        bh = 24.0 + (math.log1p(val) / log_max) * (max_h - 24.0)
        top_col = lerp_color(col, "#FFFFFF", 0.25)
        right_col = lerp_color(col, "#000000", 0.35)

        # Bar faces relative to base at (bx, floor_y)
        top_y = floor_y - bh
        front = f"{bx},{top_y:.1f} {bx + bar_w},{top_y:.1f} {bx + bar_w},{floor_y} {bx},{floor_y}"
        top_face = (
            f"{bx},{top_y:.1f} {bx + iso_dx},{top_y + iso_dy:.1f} "
            f"{bx + bar_w + iso_dx},{top_y + iso_dy:.1f} {bx + bar_w},{top_y:.1f}"
        )
        right_face = (
            f"{bx + bar_w},{top_y:.1f} {bx + bar_w + iso_dx},{top_y + iso_dy:.1f} "
            f"{bx + bar_w + iso_dx},{floor_y + iso_dy:.1f} {bx + bar_w},{floor_y}"
        )

        if not STATIC:
            delay = i * 0.14
            c.styles.append(f"""
            @keyframes bar-grow-{i} {{
              0% {{ transform: translateY({bh:.1f}px) scaleY(0.05); opacity: 0; }}
              100% {{ transform: translateY(0) scaleY(1); opacity: 1; }}
            }}
            @keyframes val-pop-{i} {{
              0%, 60% {{ opacity: 0; transform: translateY(8px); }}
              100% {{ opacity: 1; transform: translateY(0); }}
            }}
            .iso-bar-{i} {{ transform-box: fill-box; transform-origin: bottom center; animation: bar-grow-{i} 0.9s cubic-bezier(.22,.8,.32,1) {delay:.2f}s both; }}
            .iso-val-{i} {{ animation: val-pop-{i} 1.0s ease-out {delay:.2f}s both; }}
            """)
        b_cls = "" if STATIC else f' class="iso-bar-{i}"'
        v_cls = "" if STATIC else f' class="iso-val-{i}"'

        c.body.append(
            f'<g{b_cls}>'
            f'<polygon points="{front}" fill="{col}"/>'
            f'<polygon points="{right_face}" fill="{right_col}"/>'
            f'<polygon points="{top_face}" fill="{top_col}"/>'
            f'</g>'
            f'<g{v_cls}>{c.text(bx + bar_w / 2 + 6, top_y - 16, str(val), "bricolage_700", 14.0, TEXT, anchor="middle")}</g>'
            f'{c.text(bx + bar_w / 2 + 4, floor_y + 34, label, "fragment_400", 11.5, MUTED, anchor="middle")}'
        )

    # Gold 3D rank coin
    rank = compute_rank(data)
    coin_cx, coin_cy = 515, 198
    coin_cls = "" if STATIC else ' class="rank-coin"'
    c.body.append(
        f'<g transform="translate({coin_cx},{coin_cy})">'
        f'<ellipse cx="0" cy="78" rx="46" ry="9" fill="#000000" fill-opacity="0.45"/>'
        f'<g{coin_cls}>'
        f'<circle cx="0" cy="0" r="62" fill="url(#gold-rim)"/>'
        f'<circle cx="0" cy="0" r="55" fill="url(#gold-coin)" stroke="#FFF5C8" stroke-opacity="0.55" stroke-width="1.5"/>'
        f'<circle cx="0" cy="0" r="46" fill="none" stroke="#7D5109" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="3 3"/>'
        f'{c.text(0, 15, rank, "bricolage_800", 44.0, "#2B1902", anchor="middle")}'
        f'</g>'
        f'{c.text(0, 108, "OVERALL RANK", "fragment_400", 11.0, BUTTER, anchor="middle")}'
        f'</g>'
    )

    return c.render()


# ---------------------------------------------------------------------------
# Card 04b: Most Used Languages (Tilted 3D Donut with Extruded Front Walls)
# ---------------------------------------------------------------------------
def build_card_04b(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(630, 380, fonts)
    c.add_card_frame()

    c.body.append(
        f'{c.text(30, 42, "MOST USED LANGUAGES", "bricolage_800", 22.0, TEXT)}'
        f'{c.text(30, 64, "byte share across owned repositories", "fragment_400", 12.0, MUTED)}'
    )

    langs = data["languages"]
    cx, cy = 195.0, 206.0
    rx, ry = 122.0, 68.0
    irx, iry = 58.0, 32.0
    depth = 26.0

    # Build angular slices starting from -90 deg
    slices: list[dict[str, Any]] = []
    cur_deg = -90.0
    total_pct = sum(l["pct"] for l in langs) or 100.0
    for i, l in enumerate(langs):
        span = (l["pct"] / total_pct) * 360.0
        a1 = cur_deg
        a2 = cur_deg + span
        mid = (a1 + a2) / 2.0
        slices.append({
            "idx": i,
            "name": l["name"],
            "pct": l["pct"],
            "color": l["color"],
            "a1": a1,
            "a2": a2,
            "mid": mid,
            "sin_mid": math.sin(math.radians(mid)),
        })
        cur_deg = a2

    # Painter's order: draw back slices before front slices
    draw_order = sorted(slices, key=lambda s: s["sin_mid"])

    def pt(a_deg: float, r_x: float, r_y: float, dy: float = 0.0) -> tuple[float, float]:
        r = math.radians(a_deg)
        return cx + r_x * math.cos(r), cy + dy + r_y * math.sin(r)

    for s in draw_order:
        a1, a2 = s["a1"], s["a2"]
        large = 1 if (a2 - a1) > 180 else 0
        col = s["color"]
        wall_col = lerp_color(col, "#000000", 0.42)
        inner_wall_col = lerp_color(col, "#000000", 0.52)

        ox1, oy1 = pt(a1, rx, ry)
        ox2, oy2 = pt(a2, rx, ry)
        ix1, iy1 = pt(a1, irx, iry)
        ix2, iy2 = pt(a2, irx, iry)

        # Top face donut wedge
        top_d = (
            f"M {ox1:.2f},{oy1:.2f} A {rx},{ry} 0 {large},1 {ox2:.2f},{oy2:.2f} "
            f"L {ix2:.2f},{iy2:.2f} A {irx},{iry} 0 {large},0 {ix1:.2f},{iy1:.2f} Z"
        )

        # Extruded outer wall (visible mostly for lower half sin > 0)
        wall_d = (
            f"M {ox1:.2f},{oy1:.2f} A {rx},{ry} 0 {large},1 {ox2:.2f},{oy2:.2f} "
            f"L {ox2:.2f},{oy2 + depth:.2f} A {rx},{ry} 0 {large},0 {ox1:.2f},{oy1 + depth:.2f} Z"
        )
        # Inner wall (visible along upper inside edge)
        iwall_d = (
            f"M {ix1:.2f},{iy1:.2f} A {irx},{iry} 0 {large},1 {ix2:.2f},{iy2:.2f} "
            f"L {ix2:.2f},{iy2 + depth:.2f} A {irx},{iry} 0 {large},0 {ix1:.2f},{iy1 + depth:.2f} Z"
        )

        cls = ""
        if not STATIC:
            if s["idx"] == 0:
                c.styles.append("""
                @keyframes top-lift {
                  0%, 20% { transform: translateY(0px); }
                  45%, 65% { transform: translateY(-14px); }
                  85%, 100% { transform: translateY(0px); }
                }
                .top-slice { animation: top-lift 5.5s ease-in-out infinite; }
                """)
                cls = ' class="top-slice"'
            else:
                delay = s["idx"] * 0.12
                c.styles.append(f"""
                @keyframes slice-drop-{s["idx"]} {{
                  0% {{ opacity: 0; transform: translateY(-18px); }}
                  100% {{ opacity: 1; transform: translateY(0); }}
                }}
                .slice-{s["idx"]} {{ animation: slice-drop-{s["idx"]} 0.8s ease-out {delay:.2f}s both; }}
                """)
                cls = f' class="slice-{s["idx"]}"'

        c.body.append(
            f'<g{cls}>'
            f'<path d="{iwall_d}" fill="{inner_wall_col}"/>'
            f'<path d="{wall_d}" fill="{wall_col}"/>'
            f'<path d="{top_d}" fill="{col}" stroke="{BG}" stroke-width="1"/>'
            f'</g>'
        )

    # Center label inside donut
    top_pct = f"{langs[0]['pct']:.1f}%"
    c.body.append(
        f'{c.text(cx, cy - 2, langs[0]["name"], "bricolage_700", 14.0, TEXT, anchor="middle")}'
        f'{c.text(cx, cy + 16, top_pct, "fragment_400", 12.0, langs[0]["color"], anchor="middle")}'
    )

    # Legend on the right
    lx = 368
    ly = 118
    for i, l in enumerate(langs):
        row_y = ly + i * 48
        bar_w = max(14.0, (l["pct"] / 100.0) * 212.0)
        pct_str = f"{l['pct']:.1f}%"
        c.body.append(
            f'<g transform="translate({lx},{row_y})">'
            f'<circle cx="6" cy="8" r="5" fill="{l["color"]}"/>'
            f'{c.text(20, 12, l["name"], "bricolage_700", 14.5, TEXT)}'
            f'{c.text(224, 12, pct_str, "fragment_400", 13.0, MUTED, anchor="end")}'
            f'<rect x="0" y="22" width="224" height="6" rx="3" fill="{BG_ALT}"/>'
            f'<rect x="0" y="22" width="{bar_w:.1f}" height="6" rx="3" fill="{l["color"]}"/>'
            f'</g>'
        )

    return c.render()


# ---------------------------------------------------------------------------
# Card 05: Streak Card
# ---------------------------------------------------------------------------
def build_card_05(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 240, fonts)
    c.add_card_frame()

    st = data["streaks"]
    c.styles.append("""
    @keyframes flame-flicker {
      0%, 100% { transform: scale(1) rotate(-2deg); }
      35% { transform: scale(1.07, 1.12) rotate(2deg); }
      70% { transform: scale(0.96, 1.04) rotate(-1deg); }
    }
    @keyframes ring-draw {
      from { stroke-dashoffset: 377; }
      to { stroke-dashoffset: 48; }
    }
    .flame { transform-box: fill-box; transform-origin: center bottom; animation: flame-flicker 1.4s ease-in-out infinite; }
    .streak-ring { animation: ring-draw 1.4s ease-out both; }
    """)

    # Dividers
    c.body.append(
        f'<line x1="426" y1="36" x2="426" y2="204" stroke="{BORDER}" stroke-width="1.2"/>'
        f'<line x1="854" y1="36" x2="854" y2="204" stroke="{BORDER}" stroke-width="1.2"/>'
    )

    # Left: Total Contributions
    total_str = f"{st['total']:,}"
    c.body.append(
        f'{c.text(213, 66, "TOTAL CONTRIBUTIONS", "fragment_400", 13.0, MUTED, anchor="middle")}'
        f'{c.text(213, 134, total_str, "bricolage_800", 54.0, TEXT, anchor="middle")}'
        f'{c.text(213, 178, st["total_range"], "fragment_400", 12.5, SAGE, anchor="middle")}'
    )

    # Center: Current Streak with animated flame + progress ring
    ccx, ccy = 640, 108
    ring_cls = "" if STATIC else ' class="streak-ring"'
    flame_cls = "" if STATIC else ' class="flame"'
    pct = min(0.92, max(0.25, st["current"] / max(1, st["longest"])))
    circum = 2 * math.pi * 60
    offset = circum * (1.0 - pct)

    c.body.append(
        f'<circle cx="{ccx}" cy="{ccy}" r="60" fill="none" stroke="{BG_ALT}" stroke-width="7"/>'
        f'<circle cx="{ccx}" cy="{ccy}" r="60" fill="none" stroke="{TANGERINE}" stroke-width="7" '
        f'stroke-linecap="round" stroke-dasharray="{circum:.1f}" stroke-dashoffset="{offset:.1f}" '
        f'transform="rotate(-90 {ccx} {ccy})"{ring_cls}/>'
        f'<g transform="translate({ccx - 14},{ccy - 54})"{flame_cls}>'
        f'<path d="M14 0C14 0 24 8 24 18a10 10 0 11-20 0c0-5 3-9 5-12 0 3 2 5 4 5-1-4 1-8 1-11z" fill="{TANGERINE}"/>'
        f'<path d="M14 10c3 3 5 6 5 10a5 5 0 11-10 0c0-3 2-6 5-10z" fill="{BUTTER}"/>'
        f'</g>'
        f'{c.text(ccx, ccy + 20, str(st["current"]), "bricolage_800", 42.0, TEXT, anchor="middle")}'
        f'{c.text(ccx, 194, "CURRENT STREAK", "fragment_400", 12.5, TANGERINE, anchor="middle")}'
        f'{c.text(ccx, 214, st["current_range"], "fragment_400", 11.5, MUTED, anchor="middle")}'
    )

    # Right: Longest Streak
    longest_str = f"{st['longest']}d"
    c.body.append(
        f'{c.text(1067, 66, "LONGEST STREAK", "fragment_400", 13.0, MUTED, anchor="middle")}'
        f'{c.text(1067, 134, longest_str, "bricolage_800", 54.0, BUTTER, anchor="middle")}'
        f'{c.text(1067, 178, st["longest_range"], "fragment_400", 12.5, MUTED, anchor="middle")}'
    )

    return c.render()


# ---------------------------------------------------------------------------
# Card 06: Contribution Tetris (53x7 grid + gantry crane + sweep + tooltip)
# ---------------------------------------------------------------------------
def build_card_06(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 360, fonts)
    c.add_card_frame()

    days = data["days"][-371:]
    # Pad to 53*7 = 371 cells
    while len(days) < 371:
        days.insert(0, {"date": "", "count": 0, "level": 0})

    cols = 53
    rows = 7
    cell = 17.0
    gap = 4.0
    step = cell + gap  # 21.0
    grid_x = 104.0
    grid_y = 148.0
    grid_w = cols * step - gap

    c.defs.append(f"""
    <linearGradient id="tetris-sweep-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="{BUTTER}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    """)

    yr_total = sum(d["count"] for d in days)
    yr_str = f"{yr_total:,} contributions in the last year"
    c.body.append(
        f'{c.text(40, 38, "CONTRIBUTION TETRIS", "bricolage_800", 20.0, TEXT)}'
        f'{c.text(1240, 38, yr_str, "fragment_400", 12.5, MUTED, anchor="end")}'
    )

    # Crane rail above tooltip and month labels
    rail_y = 50.0
    c.body.append(
        f'<rect x="{grid_x - 8}" y="{rail_y}" width="{grid_w + 16}" height="5" rx="2.5" fill="{BORDER}"/>'
        f'<rect x="{grid_x - 8}" y="{rail_y + 1}" width="{grid_w + 16}" height="2" fill="#3A3F47"/>'
    )

    # Month labels (placed cleanly at y=134)
    last_month = ""
    for col in range(cols):
        d = days[col * rows]
        if d["date"]:
            m = dt.date.fromisoformat(d["date"]).strftime("%b")
            if m != last_month and col < cols - 2:
                c.body.append(c.text(grid_x + col * step, 134, m, "fragment_400", 11.0, MUTED))
                last_month = m

    # Weekday labels
    for r, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        c.body.append(c.text(grid_x - 14, grid_y + r * step + 13, label, "fragment_400", 11.0, MUTED, anchor="end"))

    # Find busiest day and today
    peak_idx = max(range(len(days)), key=lambda i: days[i]["count"])
    today_idx = len(days) - 1

    # Column-by-column Tetris drop + full-year clear on 16s loop
    loop = 16.0
    cells_svg: list[str] = []
    mask_rects: list[str] = []

    if not STATIC:
        for col in range(cols):
            # Drop happens sequentially over 0..48% of loop, holds until 82%, clears 84..94%
            t_start = 2.0 + (col / cols) * 45.0
            t_hit = t_start + 3.2
            t_bounce = t_hit + 1.4
            t_clear_peak = 83.0 + (col / cols) * 4.0
            t_gone = t_clear_peak + 4.5
            c.styles.append(f"""
            @keyframes col-drop-{col} {{
              0%, {t_start:.2f}% {{ transform: translateY(-48px); opacity: 0; }}
              {t_hit:.2f}% {{ transform: translateY(3px); opacity: 1; }}
              {t_bounce:.2f}%, 81% {{ transform: translateY(0px) scale(1); opacity: 1; }}
              {t_clear_peak:.2f}% {{ transform: scale(1.22); opacity: 0.9; }}
              {t_gone:.2f}%, 100% {{ transform: scale(0.1); opacity: 0; }}
            }}
            .tc-{col} {{ transform-box: fill-box; transform-origin: center; animation: col-drop-{col} {loop}s ease-out infinite; }}
            """)

    for col in range(cols):
        col_items: list[str] = []
        for row in range(rows):
            idx = col * rows + row
            d = days[idx]
            cx_cell = grid_x + col * step
            cy_cell = grid_y + row * step
            col_hex = HEAT_COLORS[d["level"]]
            col_items.append(
                f'<rect x="{cx_cell:.1f}" y="{cy_cell:.1f}" width="{cell}" height="{cell}" rx="3.5" fill="{col_hex}"/>'
            )
            mask_rects.append(
                f'<rect x="{cx_cell:.1f}" y="{cy_cell:.1f}" width="{cell}" height="{cell}" rx="3.5" fill="#FFFFFF"/>'
            )
        cls_attr = "" if STATIC else f' class="tc-{col}"'
        cells_svg.append(f'<g{cls_attr}>' + "".join(col_items) + "</g>")

    c.body.append("\n".join(cells_svg))

    # Diagonal light sweep passing through the squares via mask
    if not STATIC:
        c.defs.append(f'<mask id="tetris-mask">{"".join(mask_rects)}</mask>')
        c.styles.append("""
        @keyframes grid-sweep {
          0%, 52% { transform: translateX(-260px); opacity: 0; }
          56% { opacity: 1; }
          76% { transform: translateX(1320px); opacity: 1; }
          80%, 100% { transform: translateX(1320px); opacity: 0; }
        }
        .tetris-sweep { animation: grid-sweep 16s ease-in-out infinite; }
        """)
        c.body.append(
            f'<g mask="url(#tetris-mask)">'
            f'<rect x="0" y="{grid_y - 10}" width="180" height="{rows * step + 20}" '
            f'fill="url(#tetris-sweep-grad)" transform="skewX(-22)" class="tetris-sweep"/>'
            f'</g>'
        )

    # Gantry crane (yellow trolley + cable + claw holding a block) synced to columns
    if not STATIC:
        trolley_x_vals: list[str] = []
        trolley_kt: list[str] = []
        for col in [0, 13, 26, 39, 52]:
            u = (2.0 + (col / cols) * 45.0) / 100.0
            trolley_x_vals.append(f"{grid_x + col * step + cell / 2:.1f} {rail_y}")
            trolley_kt.append(f"{u:.3f}")
        trolley_x_vals = [f"{grid_x + cell / 2:.1f} {rail_y}"] + trolley_x_vals + [f"{grid_x + 52 * step + cell / 2:.1f} {rail_y}", f"{grid_x + cell / 2:.1f} {rail_y}"]
        trolley_kt = ["0.000"] + trolley_kt + ["0.820", "1.000"]

        c.body.append(
            f'<g>'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="{";".join(trolley_x_vals)}" keyTimes="{";".join(trolley_kt)}" '
            f'dur="{loop}s" repeatCount="indefinite"/>'
            f'<rect x="-15" y="-6" width="30" height="14" rx="4" fill="{BUTTER}"/>'
            f'<circle cx="-7" cy="1" r="2.5" fill="{BG}"/><circle cx="7" cy="1" r="2.5" fill="{BG}"/>'
            f'<line x1="0" y1="8" x2="0" y2="30" stroke="{MUTED}" stroke-width="2"/>'
            f'<path d="M-8,30 L-3,24 L3,24 L8,30" fill="none" stroke="{BUTTER}" stroke-width="2" stroke-linecap="round"/>'
            f'<rect x="-6" y="30" width="12" height="12" rx="2.5" fill="{TANGERINE}"/>'
            f'</g>'
        )

    # Today pulsing highlight ring
    t_col, t_row = today_idx // rows, today_idx % rows
    tx_c = grid_x + t_col * step
    ty_c = grid_y + t_row * step
    if not STATIC:
        c.styles.append("""
        @keyframes today-pulse { 0%, 100% { stroke-opacity: 1; } 50% { stroke-opacity: 0.25; } }
        .today-ring { animation: today-pulse 1.5s ease-in-out infinite; }
        """)
    today_cls = "" if STATIC else ' class="today-ring"'
    c.body.append(
        f'<rect x="{tx_c - 1.5:.1f}" y="{ty_c - 1.5:.1f}" width="{cell + 3}" height="{cell + 3}" '
        f'rx="4.5" fill="none" stroke="{BUTTER}" stroke-width="2"{today_cls}/>'
    )

    # Busiest day tooltip (clamped within bounds)
    p_col, p_row = peak_idx // rows, peak_idx % rows
    px_c = grid_x + p_col * step + cell / 2
    py_c = grid_y + p_row * step
    peak_day = days[peak_idx]
    tip_txt = f"Peak: {peak_day['count']} on {peak_day['date']}"
    tip_w = c.fonts.measure_text(tip_txt, "fragment_400", 11.0) + 18
    tip_x = max(grid_x, min(1240 - tip_w, px_c - tip_w / 2))
    tip_y = 92.0
    c.body.append(
        f'<circle cx="{px_c:.1f}" cy="{py_c + cell / 2:.1f}" r="4" fill="none" stroke="{TEXT}" stroke-width="1.5"/>'
        f'<line x1="{px_c:.1f}" y1="{tip_y + 24}" x2="{px_c:.1f}" y2="{py_c:.1f}" stroke="{TANGERINE}" stroke-width="1.2" stroke-dasharray="2 2"/>'
        f'<rect x="{tip_x:.1f}" y="{tip_y:.1f}" width="{tip_w:.1f}" height="24" rx="8" fill="{BG_ALT}" stroke="{TANGERINE}"/>'
        f'{c.text(tip_x + tip_w / 2, tip_y + 16, tip_txt, "fragment_400", 11.0, TEXT, anchor="middle")}'
    )

    # Legend: Less -> More
    leg_x = 975
    leg_y = 320
    c.body.append(c.text(leg_x - 10, leg_y + 12, "Less", "fragment_400", 11.0, MUTED, anchor="end"))
    for idx_h, hcol in enumerate(HEAT_COLORS):
        c.body.append(f'<rect x="{leg_x + idx_h * 20}" y="{leg_y}" width="15" height="15" rx="3" fill="{hcol}"/>')
    c.body.append(c.text(leg_x + len(HEAT_COLORS) * 20 + 6, leg_y + 12, "More", "fragment_400", 11.0, MUTED))

    return c.render()


# ---------------------------------------------------------------------------
# Card 07: Contribution Activity (Last 60 Days 3D Extruded Ribbon)
# ---------------------------------------------------------------------------
def build_card_07(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 340, fonts)
    c.add_card_frame()

    recent = data["days"][-60:]
    max_cnt = max((d["count"] for d in recent), default=1) or 1

    c.defs.append(f"""
    <linearGradient id="ribbon-front" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.92"/>
      <stop offset="55%" stop-color="{BUTTER}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0.08"/>
    </linearGradient>
    <radialGradient id="dot-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="50%" stop-color="{BUTTER}"/>
      <stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>
    </radialGradient>
    """)

    c.body.append(
        f'{c.text(40, 42, "CONTRIBUTION ACTIVITY", "bricolage_800", 22.0, TEXT)}'
        f'{c.text(40, 64, "last 60 days · 3D extruded ribbon", "fragment_400", 12.0, MUTED)}'
    )

    x_start = 74.0
    x_end = 1170.0
    y_floor = 278.0
    max_h = 152.0
    ext_dx = 34.0
    ext_dy = -26.0

    # Isometric floor grid
    for g in range(5):
        gy = y_floor - g * 6.5
        gx_off = g * 8.5
        c.body.append(
            f'<line x1="{x_start + gx_off:.1f}" y1="{gy:.1f}" x2="{x_end + gx_off:.1f}" y2="{gy:.1f}" '
            f'stroke="{BORDER}" stroke-width="0.9"/>'
        )
    for k in range(0, 60, 6):
        fx = x_start + (k / 59.0) * (x_end - x_start)
        c.body.append(
            f'<line x1="{fx:.1f}" y1="{y_floor:.1f}" x2="{fx + ext_dx:.1f}" y2="{y_floor + ext_dy:.1f}" '
            f'stroke="{BORDER}" stroke-width="0.9"/>'
        )

    pts: list[tuple[float, float, float]] = []
    for i, d in enumerate(recent):
        px = x_start + (i / 59.0) * (x_end - x_start)
        norm = d["count"] / max_cnt
        py = y_floor - (10.0 + norm * max_h)
        pts.append((px, py, norm))

    # Front face polygon
    front_pts = [f"{x_start:.1f},{y_floor:.1f}"] + [f"{px:.1f},{py:.1f}" for px, py, _ in pts] + [f"{x_end:.1f},{y_floor:.1f}"]
    roof_quads: list[str] = []
    for i in range(len(pts) - 1):
        x1, y1, n1 = pts[i]
        x2, y2, n2 = pts[i + 1]
        avg_n = (n1 + n2) / 2.0
        qcol = lerp_color(BUTTER, TANGERINE, avg_n)
        quad = (
            f"{x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f} "
            f"{x2 + ext_dx:.1f},{y2 + ext_dy:.1f} {x1 + ext_dx:.1f},{y1 + ext_dy:.1f}"
        )
        roof_quads.append(f'<polygon points="{quad}" fill="{qcol}" stroke="{qcol}" stroke-width="0.5"/>')

    ridge_d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py, _ in pts)

    if not STATIC:
        c.styles.append("""
        @keyframes ribbon-rise {
          0% { transform: translateY(45px) scaleY(0.15); opacity: 0; }
          100% { transform: translateY(0) scaleY(1); opacity: 1; }
        }
        .ribbon-3d { transform-box: fill-box; transform-origin: bottom center; animation: ribbon-rise 1.2s cubic-bezier(.22,.8,.32,1) both; }
        """)
    rib_cls = "" if STATIC else ' class="ribbon-3d"'

    c.body.append(
        f'<g{rib_cls}>'
        + "\n".join(roof_quads)
        + f'<polygon points="{" ".join(front_pts)}" fill="url(#ribbon-front)"/>'
        + f'<path id="activity-ridge" d="{ridge_d}" fill="none" stroke="{TEXT}" stroke-width="2.2" stroke-linejoin="round"/>'
        + "</g>"
    )

    # Dot riding the ridge via animateMotion
    if not STATIC:
        c.body.append(
            f'<g>'
            f'<circle cx="0" cy="0" r="11" fill="url(#dot-glow)"/>'
            f'<circle cx="0" cy="0" r="4.5" fill="#FFFFFF" stroke="{TANGERINE}" stroke-width="2"/>'
            f'<animateMotion dur="7s" repeatCount="indefinite" path="{ridge_d}"/>'
            f'</g>'
        )

    # Peak tag
    peak_i = max(range(len(recent)), key=lambda i: recent[i]["count"])
    px, py, _ = pts[peak_i]
    peak_lbl = f"Peak: {recent[peak_i]['count']} ({recent[peak_i]['date'][5:]})"
    pw = c.fonts.measure_text(peak_lbl, "fragment_400", 11.5) + 18
    tx = max(40.0, min(1240.0 - pw, px - pw / 2))
    c.body.append(
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{BUTTER}" stroke="{BG}" stroke-width="2"/>'
        f'<line x1="{px:.1f}" y1="{py - 8:.1f}" x2="{px:.1f}" y2="98" stroke="{BUTTER}" stroke-dasharray="2 2"/>'
        f'<rect x="{tx:.1f}" y="74" width="{pw:.1f}" height="24" rx="8" fill="{BG_ALT}" stroke="{BUTTER}"/>'
        f'{c.text(tx + pw / 2, 90, peak_lbl, "fragment_400", 11.5, BUTTER, anchor="middle")}'
    )

    # Date axis labels
    for idx_lbl in [0, 15, 30, 45, 59]:
        lx = pts[idx_lbl][0]
        c.body.append(c.text(lx, 312, recent[idx_lbl]["date"][5:], "fragment_400", 11.0, MUTED, anchor="middle"))

    return c.render()


# ---------------------------------------------------------------------------
# Card 08: Trophy Cabinet (7 auto-ranked 3D metal trophies)
# ---------------------------------------------------------------------------
def trophy_tier(val: float, gold_t: float, silver_t: float) -> tuple[str, str, float]:
    if val >= gold_t:
        return "GOLD", "S", 1.0
    if val >= silver_t:
        return "SILVER", "A", min(0.96, val / gold_t)
    return "BRONZE", "B", min(0.92, val / silver_t)


def build_card_08(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 340, fonts)
    c.add_card_frame()

    c.body.append(
        f'{c.text(40, 42, "TROPHY CABINET", "bricolage_800", 22.0, TEXT)}'
        f'{c.text(40, 64, "7 auto-ranked 3D metal trophies with turntable sheen & spotlights", "fragment_400", 12.0, MUTED)}'
    )

    categories = [
        ("Commits", data["commits"], 500, 150),
        ("Stars", data["stars"], 80, 20),
        ("PRs", data["prs"], 30, 10),
        ("Repos", data["repos"], 20, 8),
        ("Followers", data["followers"], 40, 15),
        ("Issues", data["issues"], 18, 6),
        ("Years", data["years"], 3, 1.5),
    ]

    tier_palettes = {
        "GOLD": ("#FFF3B8", BUTTER, "#B97816", "#6A4006"),
        "SILVER": ("#FFFFFF", "#D8DDE6", "#8E97A6", "#4B525E"),
        "BRONZE": ("#FFD1B0", "#DF8E5C", "#9A4D24", "#54270F"),
    }

    for i, (cat, val, g_t, s_t) in enumerate(categories):
        tier, rank_ch, prog = trophy_tier(float(val), g_t, s_t)
        c1, c2, c3, c4 = tier_palettes[tier]
        gid = f"trophy-grad-{i}"
        spot_id = f"spot-{i}"

        if STATIC:
            c.defs.append(
                f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="0%">'
                f'<stop offset="0%" stop-color="{c3}"/><stop offset="35%" stop-color="{c1}"/>'
                f'<stop offset="65%" stop-color="{c2}"/><stop offset="100%" stop-color="{c4}"/></linearGradient>'
            )
        else:
            # Cylindrical gradient sliding like a turntable
            c.defs.append(
                f'<linearGradient id="{gid}" x1="-100%" y1="0%" x2="100%" y2="0%">'
                f'<stop offset="0%" stop-color="{c3}"/><stop offset="25%" stop-color="{c1}"/>'
                f'<stop offset="50%" stop-color="{c2}"/><stop offset="75%" stop-color="{c1}"/>'
                f'<stop offset="100%" stop-color="{c3}"/>'
                f'<animate attributeName="x1" values="-100%;0%" dur="3.8s" repeatCount="indefinite"/>'
                f'<animate attributeName="x2" values="100%;200%" dur="3.8s" repeatCount="indefinite"/>'
                f'</linearGradient>'
            )
        c.defs.append(
            f'<linearGradient id="{spot_id}" x1="0%" y1="0%" x2="0%" y2="100%">'
            f'<stop offset="0%" stop-color="{c2}" stop-opacity="0.22"/>'
            f'<stop offset="100%" stop-color="{BG}" stop-opacity="0"/></linearGradient>'
        )

        cx = 128.0 + i * 170.0
        if not STATIC:
            c.styles.append(f"""
            @keyframes trophy-float-{i} {{
              0%, 100% {{ transform: translateY(0px); }}
              50% {{ transform: translateY(-7px); }}
            }}
            .tf-{i} {{ animation: trophy-float-{i} 3.6s ease-in-out {i * 0.25:.2f}s infinite; }}
            """)
        fl_cls = "" if STATIC else f' class="tf-{i}"'

        # Spotlight + floating 3D cup + 3D pedestal + progress bar
        c.body.append(
            f'<g transform="translate({cx:.1f},0)">'
            f'<polygon points="-28,74 28,74 62,250 -62,250" fill="url(#{spot_id})"/>'
            f'<g transform="translate(0,136)"{fl_cls}>'
            # Trophy handles
            f'<path d="M-24,-22 C-42,-22 -42,8 -22,12" fill="none" stroke="url(#{gid})" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M24,-22 C42,-22 42,8 22,12" fill="none" stroke="url(#{gid})" stroke-width="5" stroke-linecap="round"/>'
            # Trophy cup
            f'<path d="M-26,-30 L26,-30 L20,10 C18,22 -18,22 -20,10 Z" fill="url(#{gid})" stroke="{c1}" stroke-opacity="0.45"/>'
            f'<ellipse cx="0" cy="-30" rx="26" ry="5" fill="{c1}" fill-opacity="0.75"/>'
            # Stem + base
            f'<rect x="-6" y="18" width="12" height="18" fill="url(#{gid})"/>'
            f'<polygon points="-18,36 18,36 22,46 -22,46" fill="url(#{gid})"/>'
            # Engraved rank
            f'{c.text(0, -1, rank_ch, "bricolage_800", 20.0, c4, anchor="middle")}'
            f'</g>'
            # 3D Pedestal
            f'<g transform="translate(0,224)">'
            f'<polygon points="-48,-10 0,-22 48,-10 0,2" fill="#2A2E35"/>'
            f'<polygon points="-48,-10 0,2 0,48 -48,36" fill="#1C1F24"/>'
            f'<polygon points="48,-10 0,2 0,48 48,36" fill="#14161A"/>'
            f'{c.text(0, 20, cat.upper(), "fragment_400", 11.0, TEXT, anchor="middle")}'
            f'{c.text(0, 38, f"{val} · {tier}", "fragment_400", 10.5, c2, anchor="middle")}'
            f'</g>'
            # Progress bar under pedestal
            f'<rect x="-46" y="290" width="92" height="6" rx="3" fill="{BG_ALT}"/>'
            f'<rect x="-46" y="290" width="{92 * prog:.1f}" height="6" rx="3" fill="{c2}"/>'
            f'</g>'
        )

    return c.render()


# ---------------------------------------------------------------------------
# Card 09: GitHub Achievements (Hexagon Badges + Original Glyphs + x2/x3)
# ---------------------------------------------------------------------------
ACHIEVEMENT_GLYPHS = {
    "pull-shark": (
        TANGERINE,
        "M-12,-4 L12,-4 L8,10 L-8,10 Z M0,-14 L6,-4 L-6,-4 Z",
    ),
    "quickdraw": (
        BUTTER,
        "M2,-14 L-8,2 L0,2 L-2,14 L10,-2 L1,-2 Z",
    ),
    "yolo": (
        BLUSH,
        "M-12,4 L0,-14 L12,4 L5,4 L5,13 L-5,13 L-5,4 Z",
    ),
    "starstruck": (
        BUTTER,
        "M0,-14 L4,-4 L14,-4 L6,3 L9,13 L0,7 L-9,13 L-6,3 L-14,-4 L-4,-4 Z",
    ),
    "pair-extraordinaire": (
        SAGE,
        "M-6,-4 A5,5 0 1,1 -6,-4.1 M6,-4 A5,5 0 1,1 6,-4.1 M-12,12 C-12,6 -2,6 -2,12 M2,12 C2,6 12,6 12,12",
    ),
    "galaxy-brain": (
        TANGERINE,
        "M0,-13 A11,11 0 1,0 0,9 A11,11 0 1,0 0,-13 M-5,-2 L5,-2 M0,-7 L0,3",
    ),
}


def build_card_09(fonts: FontManager, data: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 260, fonts)
    c.add_card_frame()

    c.body.append(
        f'{c.text(40, 42, "GITHUB ACHIEVEMENTS", "bricolage_800", 22.0, TEXT)}'
        f'{c.text(40, 64, "scraped from github.com/Padalingapraveen?tab=achievements", "fragment_400", 12.0, MUTED)}'
    )

    items = data["achievements"][:6]
    n = len(items)
    spacing = min(200.0, 1140.0 / max(1, n))
    start_x = 640.0 - ((n - 1) * spacing) / 2.0

    for i, ach in enumerate(items):
        hx = start_x + i * spacing
        hy = 152.0
        col, glyph = ACHIEVEMENT_GLYPHS.get(
            ach["slug"],
            (SAGE, "M0,-13 L11,0 L0,13 L-11,0 Z"),
        )
        op = 1.0 if ach.get("earned", True) else 0.42
        tier = ach.get("tier", "")

        if not STATIC:
            c.styles.append(f"""
            @keyframes hex-flip-{i} {{
              0%, 6% {{ transform: scaleX(0.1) rotate(-35deg); opacity: 0; }}
              16%, 72% {{ transform: scaleX(1) rotate(0deg); opacity: {op}; }}
              80% {{ transform: scaleX(0.08) rotate(0deg); opacity: {op}; }}
              88%, 100% {{ transform: scaleX(1) rotate(0deg); opacity: {op}; }}
            }}
            .hex-{i} {{ transform-box: fill-box; transform-origin: center; animation: hex-flip-{i} 10s ease-in-out {i * 0.35:.2f}s infinite; }}
            """)
        h_cls = "" if STATIC else f' class="hex-{i}"'

        # Hexagon points r=48
        pts = " ".join(
            f"{48 * math.cos(math.radians(a)):.1f},{48 * math.sin(math.radians(a)):.1f}"
            for a in range(-90, 270, 60)
        )
        inner_pts = " ".join(
            f"{40 * math.cos(math.radians(a)):.1f},{40 * math.sin(math.radians(a)):.1f}"
            for a in range(-90, 270, 60)
        )

        tier_chip = ""
        if tier:
            tier_chip = (
                f'<rect x="16" y="-44" width="30" height="20" rx="10" fill="{col}"/>'
                f'{c.text(31, -30, tier, "fragment_400", 11.5, BG, anchor="middle")}'
            )

        c.body.append(
            f'<g transform="translate({hx:.1f},{hy:.1f})" opacity="{op}">'
            f'<g{h_cls}>'
            f'<polygon points="{pts}" fill="{BG_ALT}" stroke="{col}" stroke-width="2.5"/>'
            f'<polygon points="{inner_pts}" fill="none" stroke="{col}" stroke-opacity="0.3" stroke-width="1"/>'
            f'<path d="{glyph}" fill="{col}" fill-opacity="0.88" stroke="{col}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'{tier_chip}'
            f'</g>'
            f'{c.text(0, 72, ach["name"], "bricolage_700", 14.0, TEXT, anchor="middle")}'
            f'</g>'
        )

    return c.render()


# ---------------------------------------------------------------------------
# Card 10: 4 Solid-Colour Highlight Cards (Certifications from Resume)
# ---------------------------------------------------------------------------
def build_card_10(fonts: FontManager, icons: dict[str, Any]) -> str:
    c = SVGCanvas(1280, 250, fonts)
    c.add_card_frame()

    c.defs.append("""
    <linearGradient id="card-shine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    """)

    c.body.append(
        f'{c.text(40, 38, "CERTIFICATIONS & CREDENTIALS", "bricolage_800", 20.0, TEXT)}'
        f'{c.text(1240, 38, "verified credentials from resume", "fragment_400", 12.0, MUTED, anchor="end")}'
    )

    certs = PROFILE["certifications"]
    cw = 286.0
    ch = 166.0
    gap = 18.0
    start_x = 41.0
    cy = 58.0

    for i, cert in enumerate(certs):
        x = start_x + i * (cw + gap)
        clip_id = f"cert-clip-{i}"
        c.defs.append(f'<clipPath id="{clip_id}"><rect x="0" y="0" width="{cw}" height="{ch}" rx="16"/></clipPath>')

        if not STATIC:
            c.styles.append(f"""
            @keyframes cert-float-{i} {{ 0%, 100% {{ transform: translateY(0px); }} 50% {{ transform: translateY(-4px); }} }}
            @keyframes cert-shine-{i} {{
              0%, 35% {{ transform: translateX(-140px); }}
              55%, 100% {{ transform: translateX(380px); }}
            }}
            .cf-{i} {{ animation: cert-float-{i} 4s ease-in-out {i * 0.3:.2f}s infinite; }}
            .cs-{i} {{ animation: cert-shine-{i} 6s ease-in-out {i * 0.5:.2f}s infinite; }}
            """)
        fl_cls = "" if STATIC else f' class="cf-{i}"'
        sh_el = (
            ""
            if STATIC
            else f'<rect x="0" y="0" width="90" height="{ch}" fill="url(#card-shine)" transform="skewX(-20)" class="cs-{i}"/>'
        )

        c.body.append(
            f'<g transform="translate({x:.1f},{cy:.1f})">'
            f'<g{fl_cls} clip-path="url(#{clip_id})">'
            f'<rect width="{cw}" height="{ch}" rx="16" fill="{cert["bg"]}"/>'
            # Big faded logo watermark
            f'{icon_svg(icons, cert["icon"], cw - 42, ch - 42, 118, BG, opacity=0.12)}'
            f'<rect x="18" y="16" width="84" height="22" rx="11" fill="{BG}" fill-opacity="0.14"/>'
            f'{c.text(60, 31, cert["badge"], "fragment_400", 10.5, BG, anchor="middle")}'
            f'{c.text(18, 70, cert["title"], "bricolage_800", 19.0, BG)}'
            f'{c.text(18, 94, cert["subtitle"], "bricolage_500", 13.5, BG)}'
            f'{c.text(18, 120, cert["detail"], "fragment_400", 11.0, BG)}'
            f'<rect x="18" y="138" width="{cw - 36}" height="7" rx="3.5" fill="{BG}" fill-opacity="0.2"/>'
            f'<rect x="18" y="138" width="{(cw - 36) * cert["progress"]:.1f}" height="7" rx="3.5" fill="{BG}"/>'
            f'{sh_el}'
            f'</g></g>'
        )

    return c.render()


# ---------------------------------------------------------------------------
# Card 11a..11d: 4 Pinned-Repo Style Project Half-Cards (630x210 each)
# ---------------------------------------------------------------------------
def build_project_card(
    fonts: FontManager,
    icons: dict[str, Any],
    proj: dict[str, Any],
    idx: int,
) -> str:
    c = SVGCanvas(630, 210, fonts)
    c.defs.append("""
    <linearGradient id="proj-shine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="proj-clip"><rect x="0" y="0" width="630" height="210" rx="18"/></clipPath>
    """)

    if not STATIC:
        c.styles.append(f"""
        @keyframes proj-shine-{idx} {{
          0%, 40% {{ transform: translateX(-200px); }}
          65%, 100% {{ transform: translateX(760px); }}
        }}
        .ps-{idx} {{ animation: proj-shine-{idx} 7s ease-in-out {idx * 0.6:.2f}s infinite; }}
        """)

    bg_col = proj["bg"]
    # Two-line wrapped description using hmtx
    lines = c.fonts.wrap_text(proj["desc"], "bricolage_500", 15.0, 560.0, max_lines=2)

    # Repo name + Public chip
    repo_w = c.fonts.measure_text(proj["repo"], "bricolage_800", 24.0)
    pub_x = min(530.0, 32.0 + repo_w + 14.0)

    # Language pill & tech-logo chips at bottom
    lang_txt = proj["lang"]
    lang_w = c.fonts.measure_text(lang_txt, "fragment_400", 12.0) + 32.0

    chips_svg: list[str] = []
    chip_x = 32.0 + lang_w + 12.0
    for slug in proj["tech"]:
        title = icons[slug]["title"]
        cw = c.fonts.measure_text(title, "fragment_400", 11.5) + 38.0
        chips_svg.append(
            f'<g transform="translate({chip_x:.1f},152)">'
            f'<rect width="{cw:.1f}" height="28" rx="14" fill="{BG}" fill-opacity="0.14"/>'
            f'{icon_svg(icons, slug, 15, 14, 14, BG)}'
            f'{c.text(28, 18.5, title, "fragment_400", 11.5, BG)}'
            f'</g>'
        )
        chip_x += cw + 8.0

    sh_el = (
        ""
        if STATIC
        else f'<rect x="0" y="0" width="120" height="210" fill="url(#proj-shine)" transform="skewX(-22)" class="ps-{idx}"/>'
    )

    c.body.append(
        f'<g clip-path="url(#proj-clip)">'
        f'<rect width="630" height="210" rx="18" fill="{bg_col}"/>'
        f'{icon_svg(icons, proj["tech"][0], 565, 152, 130, BG, opacity=0.11)}'
        # Repo title & Public chip
        f'{c.text(32, 46, proj["repo"], "bricolage_800", 24.0, BG)}'
        f'<rect x="{pub_x:.1f}" y="25" width="64" height="24" rx="12" fill="{BG}" fill-opacity="0.16" stroke="{BG}" stroke-opacity="0.35"/>'
        f'{c.text(pub_x + 32, 41, "Public", "fragment_400", 11.5, BG, anchor="middle")}'
        # Arrow badge top-right
        f'<circle cx="584" cy="38" r="15" fill="{BG}" fill-opacity="0.16"/>'
        f'<path d="M579,43 L589,33 M582,33 L589,33 L589,40" fill="none" stroke="{BG}" stroke-width="2" stroke-linecap="round"/>'
        # Two-line description
        + "".join(
            c.text(32, 82 + li * 23, ltxt, "bricolage_500", 15.0, BG)
            for li, ltxt in enumerate(lines)
        )
        # Language pill
        + f'<rect x="32" y="152" width="{lang_w:.1f}" height="28" rx="14" fill="{BG}"/>'
        + f'<circle cx="46" cy="166" r="4.5" fill="{bg_col}"/>'
        + c.text(58, 170.5, lang_txt, "fragment_400", 12.0, TEXT)
        + "".join(chips_svg)
        + sh_el
        + "</g>"
    )

    return c.render()


# ---------------------------------------------------------------------------
# Card 12a..12g: 7 Link Buttons (172x66 each)
# ---------------------------------------------------------------------------
def build_button_card(
    fonts: FontManager,
    icons: dict[str, Any],
    link: dict[str, Any],
    idx: int,
) -> str:
    c = SVGCanvas(172, 66, fonts)
    c.add_card_frame(rx=14)
    col = link["color"]

    c.defs.append(
        f'<linearGradient id="btn-glow-{idx}" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'<stop offset="0%" stop-color="{col}" stop-opacity="0.2"/>'
        f'<stop offset="50%" stop-color="{col}" stop-opacity="1"/>'
        f'<stop offset="100%" stop-color="{col}" stop-opacity="0.2"/></linearGradient>'
    )
    if not STATIC:
        c.styles.append(f"""
        @keyframes glow-line-{idx} {{
          0%, 100% {{ opacity: 0.55; transform: scaleX(0.72); }}
          50% {{ opacity: 1; transform: scaleX(1); }}
        }}
        .gl-{idx} {{ transform-box: fill-box; transform-origin: center; animation: glow-line-{idx} 2.8s ease-in-out {idx * 0.2:.2f}s infinite; }}
        """)
    gl_cls = "" if STATIC else f' class="gl-{idx}"'

    c.body.append(
        f'{icon_svg(icons, link["icon"], 34, 30, 22, col)}'
        f'{c.text(56, 35, link["label"], "bricolage_700", 15.5, TEXT)}'
        f'<rect x="18" y="56" width="136" height="3.5" rx="1.8" fill="url(#btn-glow-{idx})"{gl_cls}/>'
    )
    return c.render()


# ---------------------------------------------------------------------------
# Card 13: Monospace Typewriter Footer
# ---------------------------------------------------------------------------
def build_card_13(fonts: FontManager) -> str:
    c = SVGCanvas(1280, 72, fonts)
    c.add_card_frame()

    msg = "Thanks for stopping by — let's build something that scales."
    msg_w = c.fonts.measure_text(msg, "fragment_400", 16.0)
    x_start = (1280.0 - msg_w) / 2.0

    if not STATIC:
        steps = len(msg)
        c.styles.append(f"""
        @keyframes ftr-type {{
          0%, 5% {{ clip-path: inset(0 {msg_w + 10:.1f}px 0 0); }}
          55%, 88% {{ clip-path: inset(0 0px 0 0); }}
          96%, 100% {{ clip-path: inset(0 {msg_w + 10:.1f}px 0 0); }}
        }}
        @keyframes ftr-cur {{
          0%, 5% {{ transform: translateX(0px); }}
          55%, 88% {{ transform: translateX({msg_w + 5:.1f}px); }}
          96%, 100% {{ transform: translateX(0px); }}
        }}
        @keyframes ftr-blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
        .ftr-t {{ animation: ftr-type 10s steps({steps}, end) infinite; }}
        .ftr-c {{ animation: ftr-cur 10s steps({steps}, end) infinite; }}
        .ftr-b {{ animation: ftr-blink 0.9s step-end infinite; }}
        """)
        c.body.append(
            f'<g transform="translate({x_start:.1f},0)">'
            f'<g class="ftr-t">{c.text(0, 42, msg, "fragment_400", 16.0, TEXT)}</g>'
            f'<g class="ftr-c"><rect x="0" y="27" width="10" height="18" rx="2" fill="{TANGERINE}" class="ftr-b"/></g>'
            f'</g>'
        )
    else:
        c.body.append(
            f'{c.text(x_start, 42, msg, "fragment_400", 16.0, TEXT)}'
            f'<rect x="{x_start + msg_w + 5:.1f}" y="27" width="10" height="18" rx="2" fill="{TANGERINE}"/>'
        )
    return c.render()


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    icons = json.loads(ICONS_PATH.read_text(encoding="utf-8"))
    fonts = FontManager()
    if fonts.using_fallback:
        print("[info] Using local system fallback fonts (run online to cache @fontsource WOFFs).")

    data = fetch_github_data(PROFILE["username"])
    print(f"[info] Rendering cards for {PROFILE['username']} (sample={data['is_sample']}, static={STATIC})")

    outputs: dict[str, str] = {
        "01-header.svg": build_card_01(fonts, icons, data),
        "02-about.svg": build_card_02(fonts, icons, data),
        "03-tech-stack.svg": build_card_03(fonts, icons),
        "04a-stats.svg": build_card_04a(fonts, data),
        "04b-languages.svg": build_card_04b(fonts, data),
        "05-streak.svg": build_card_05(fonts, data),
        "06-tetris.svg": build_card_06(fonts, data),
        "07-activity.svg": build_card_07(fonts, data),
        "08-trophy.svg": build_card_08(fonts, data),
        "09-achievements.svg": build_card_09(fonts, data),
        "10-certifications.svg": build_card_10(fonts, icons),
    }

    for idx, proj in enumerate(PROFILE["projects"]):
        suffix = chr(ord("a") + idx)
        # Merge live GitHub repo description/language if matching repo exists
        live_repo = data.get("repo_meta", {}).get(proj["repo"].lower())
        merged = dict(proj)
        if live_repo:
            if live_repo["description"]:
                merged["desc"] = live_repo["description"]
            if live_repo["lang"]:
                merged["lang"] = live_repo["lang"]
            if live_repo["url"]:
                merged["url"] = live_repo["url"]
        outputs[f"11{suffix}-project.svg"] = build_project_card(fonts, icons, merged, idx)

    for idx, link in enumerate(PROFILE["links"]):
        suffix = chr(ord("a") + idx)
        outputs[f"12{suffix}-btn.svg"] = build_button_card(fonts, icons, link, idx)

    outputs["13-footer.svg"] = build_card_13(fonts)

    for fname, svg in outputs.items():
        out_path = CARDS_DIR / fname
        out_path.write_text(svg, encoding="utf-8")
        print(f"  wrote {fname} ({len(svg.encode('utf-8')) // 1024} KB)")


if __name__ == "__main__":
    main()

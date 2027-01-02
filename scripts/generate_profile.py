import base64
import json
import math
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone

USERNAME = os.getenv("GITHUB_USERNAME", "byt3sh4d0w")
TOKEN = os.getenv("GITHUB_TOKEN", "")
DISPLAY_NAME = os.getenv("PROFILE_DISPLAY_NAME", "AYUSH")
TAGLINE = "if it runs, I can break it. if it's broken, I can fix it."
ASSETS_DIR = "assets"
os.makedirs(ASSETS_DIR, exist_ok=True)

STACK_ITEMS = [
    ("Python", "#3776ab", "Py"),
    ("Rust", "#dea584", "Rs"),
    ("TypeScript", "#3178c6", "TS"),
    ("HTML", "#e34f26", "5"),
    ("Java", "#f89820", "Jv"),
    ("CSS", "#563d7c", "3"),
    ("JavaScript", "#f7df1e", "JS"),
    ("Shell", "#89e051", "$"),
    ("Inno Setup", "#2b5b84", "IS"),
    ("PHP", "#777bb4", "php"),
]

PIXEL_FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
}


def esc(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def gh_rest(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_contributions_graphql():
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        avatarUrl
        contributionsCollection {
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
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-generator",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        user = data.get("data", {}).get("user") or {}
        cal = (
            user.get("contributionsCollection", {})
            .get("contributionCalendar", {})
        )
        return {
            "avatar_url": user.get("avatarUrl", ""),
            "total": cal.get("totalContributions", 0),
            "weeks": cal.get("weeks", []),
        }
    except Exception:
        return None


def load_avatar_data_uri(fallback_url=""):
    local_avatar = os.path.join(ASSETS_DIR, "avatar.png")
    if os.path.exists(local_avatar):
        with open(local_avatar, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    return fallback_url


PREFERRED_PROJECTS = [
    "DevLens",
    "universal-device-dashboard",
    "Nexsus-Downloder",
    "my-online-shop",
    "Deadman-Switch",
    "Smart-Attendance",
]

_ICON_PATH_CACHE = {}


def fetch_icon_path(slug):
    if not slug:
        return None
    if slug in _ICON_PATH_CACHE:
        return _ICON_PATH_CACHE[slug]
    path = None
    try:
        req = urllib.request.Request(
            f"https://simpleicons.org/icons/{slug}.svg",
            headers={"User-Agent": f"{USERNAME}-profile-generator"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            svg_text = resp.read().decode("utf-8", "ignore")
        m = re.search(r'<path d="([^"]+)"', svg_text)
        if m:
            path = m.group(1)
    except Exception:
        path = None
    _ICON_PATH_CACHE[slug] = path
    return path


def fetch_avatar_data_uri(url):
    if not url:
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"{USERNAME}-profile-generator"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        if raw.startswith(b"\x89PNG"):
            mime = "image/png"
        elif raw.startswith(b"\xff\xd8"):
            mime = "image/jpeg"
        elif raw.startswith(b"GIF8"):
            mime = "image/gif"
        elif raw.startswith(b"RIFF"):
            mime = "image/webp"
        else:
            mime = resp.headers.get_content_type() or "image/png"
        return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        return url


def search_count(query):
    try:
        url = "https://api.github.com/search/issues?q=" + urllib.parse.quote_plus(query)
        return int(gh_rest(url).get("total_count", 0))
    except Exception:
        return 0


def compute_streaks(weeks):
    days = []
    for week in weeks or []:
        for d in week.get("contributionDays", []):
            days.append((d.get("date", ""), int(d.get("contributionCount", 0))))
    days.sort()
    longest = current = 0
    run = 0
    for _, count in days:
        run = run + 1 if count > 0 else 0
        longest = max(longest, run)
    # current streak: walk back, allowing today (last day) to be 0
    idx = len(days) - 1
    if idx >= 0 and days[idx][1] == 0:
        idx -= 1
    while idx >= 0 and days[idx][1] > 0:
        current += 1
        idx -= 1
    return current, longest


def order_projects(public_repos):
    by_name = {r.get("name"): r for r in public_repos}
    ordered = [by_name[n] for n in PREFERRED_PROJECTS if n in by_name]
    for r in public_repos:
        name = r.get("name", "")
        if name != USERNAME and r not in ordered:
            ordered.append(r)
    return ordered


def fetch_profile_data():
    user = gh_rest(f"https://api.github.com/users/{USERNAME}")
    repos = gh_rest(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=updated")
    public_repos = [r for r in repos if not r.get("fork")]

    lang_counts = {}
    for r in public_repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    total_lang = sum(lang_counts.values()) or 1
    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    lang_pcts = [(name, round(count * 100 / total_lang)) for name, count in top_langs]

    gql = fetch_contributions_graphql()
    local_avatar = load_avatar_data_uri("")
    if local_avatar.startswith("data:"):
        avatar_uri = local_avatar
    else:
        # Embed as data URI: GitHub serves SVGs as <img>, which cannot load external images.
        avatar_uri = fetch_avatar_data_uri(
            (gql or {}).get("avatar_url") or user.get("avatar_url", "")
        )

    current_streak, longest_streak = compute_streaks((gql or {}).get("weeks") or [])
    ordered_projects = order_projects(public_repos)

    return {
        "repos_count": user.get("public_repos", len(public_repos)),
        "stars": sum(r.get("stargazers_count", 0) for r in public_repos),
        "followers": user.get("followers", 0),
        "prs": search_count(f"author:{USERNAME} type:pr"),
        "issues": search_count(f"author:{USERNAME} type:issue"),
        "commits_total": (gql or {}).get("total", 0),
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "avatar_uri": avatar_uri,
        "avatar_url": user.get("avatar_url", ""),
        "langs": lang_pcts or [("Python", 49), ("Rust", 27), ("TypeScript", 14), ("HTML", 6), ("Java", 4)],
        "projects": ordered_projects[:4],
        "all_projects": ordered_projects,
        "calendar": gql,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }


def write_svg(name, content):
    with open(os.path.join(ASSETS_DIR, name), "w", encoding="utf-8") as f:
        f.write(content)


def build_banner(data):
    # Profile avatar frame + animated pixel name (AYUSH)
    avatar_block = ""
    if data["avatar_uri"]:
        avatar_block = f'''
  <defs>
    <clipPath id="avatarClip">
      <rect x="34" y="28" width="116" height="116" rx="14"/>
    </clipPath>
  </defs>
  <rect x="30" y="24" width="124" height="124" rx="16" fill="#180a0a" stroke="#e61c24" stroke-width="2">
    <animate attributeName="stroke-opacity" values="0.35;1;0.35" dur="2.6s" repeatCount="indefinite"/>
  </rect>
  <image href="{esc(data['avatar_uri'])}" x="34" y="28" width="116" height="116" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>
'''
    else:
        avatar_block = '''
  <rect x="30" y="24" width="124" height="124" rx="16" fill="#180a0a" stroke="#e61c24" stroke-width="2"/>
  <text x="92" y="96" text-anchor="middle" font-family="ui-monospace, monospace" font-size="34" font-weight="700" fill="#ff3b3b">@</text>
'''

    pixel_rects = []
    start_x = 190
    start_y = 28
    cell = 13
    gap = 3
    cursor_x = start_x
    for ch in DISPLAY_NAME.upper():
        glyph = PIXEL_FONT_5X7.get(ch)
        if not glyph:
            cursor_x += 4 * (cell + gap)
            continue
        for r_idx, row in enumerate(glyph):
            for c_idx, bit in enumerate(row):
                if bit == "1":
                    delay = round(((r_idx + c_idx) % 7) * 0.12, 2)
                    px = cursor_x + c_idx * (cell + gap)
                    py = start_y + r_idx * (cell + gap)
                    pixel_rects.append(
                        f'<rect x="{px}" y="{py}" width="{cell}" height="{cell}" rx="2" fill="#e61c24">'
                        f'<animate attributeName="opacity" values="0.45;1;0.65;0.45" dur="2.4s" begin="{delay}s" repeatCount="indefinite"/>'
                        f'</rect>'
                    )
        cursor_x += 6 * (cell + gap)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="215" viewBox="0 0 880 215">
  <rect width="880" height="215" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  {avatar_block}
  {''.join(pixel_rects)}
  <text x="190" y="180" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="16" font-weight="700" fill="#f3f4f6">{esc(TAGLINE)}</text>
</svg>'''
    write_svg("banner.svg", svg)


def build_about_log(data):
    names = [p.get("name", "repo") for p in data["projects"]]
    total = (data.get("calendar") or {}).get("total", 0)
    rows = [
        ("2ae9794", f"(HEAD -> main) working on {names[0] if names else 'Nexsus-Downloder: Cross-platform download manager'}", "this week", True),
        ("b83fbd9", f"worked on {names[1] if len(names) > 1 else 'my-online-shop'}", "this week", False),
        ("388d6a8", f"worked on {names[2] if len(names) > 2 else 'DevLens'}", "this week", False),
        ("aa5c85f", f"made {total} contributions in the last year", str(datetime.now().year), False),
        ("c0073d1", f"kept a {data.get('current_streak') or data.get('longest_streak') or 0} day streak going", "today", False),
        ("8e51152", "init: Python developer", "since 2024", False),
    ]
    lines = []
    for i, (sha, msg, when, head) in enumerate(rows):
        y = 76 + i * 33
        stroke = "#ff4d4d" if head else "#e5e7eb"
        marker = (
            f'<rect x="31" y="{y-8}" width="12" height="12" rx="2" fill="none" stroke="#ff2a2a" stroke-width="2"/>'
            if head
            else f'<rect x="31" y="{y-8}" width="12" height="12" rx="2" fill="#e61c24"/>'
        )
        lines.append(
            f'{marker}<text x="58" y="{y+2}" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">{esc(sha)}</text>'
            f'<text x="132" y="{y+2}" font-family="ui-monospace, monospace" font-size="13" font-weight="600" fill="{stroke}">{esc(msg)}</text>'
            f'<text x="848" y="{y+2}" text-anchor="end" font-family="ui-monospace, monospace" font-size="12" fill="#736666">{esc(when)}</text>'
        )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="262" viewBox="0 0 880 262">
  <rect width="880" height="262" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">about</text>
  <text x="112" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">git log --graph</text>
  <line x1="37" y1="80" x2="37" y2="238" stroke="#e61c24" stroke-width="2" opacity="0.7"/>
  {''.join(lines)}
</svg>'''
    write_svg("about_log.svg", svg)


def build_stack():
    cards = []
    for i, (label, accent, badge) in enumerate(STACK_ITEMS):
        row, col = divmod(i, 8)
        x = 28 + col * 104
        y = 62 + row * 102
        delay = round(i * 0.08, 2)
        cards.append(f'''
  <g transform="translate({x},{y})">
    <rect width="94" height="88" rx="10" fill="#160c0c" stroke="#2e1515" stroke-width="1">
      <animate attributeName="stroke" values="#2e1515;#e61c24;#2e1515" dur="4s" begin="{delay}s" repeatCount="indefinite"/>
    </rect>
    <rect x="31" y="14" width="32" height="32" rx="7" fill="{accent}"/>
    <text x="47" y="35" text-anchor="middle" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#0d0808">{esc(badge)}</text>
    <text x="47" y="70" text-anchor="middle" font-family="ui-monospace, monospace" font-size="11" fill="#e5e7eb">{esc(label)}</text>
  </g>''')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="278" viewBox="0 0 880 278">
  <rect width="880" height="278" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">stack</text>
  <text x="112" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">ls ~/stack | wc -l  {len(STACK_ITEMS)}</text>
  {''.join(cards)}
</svg>'''
    write_svg("stack.svg", svg)


def build_stats_and_langs(data):
    colors = ["#e61c24", "#d9d9d9", "#e06c6c", "#8f1d21", "#5c4a4a"]
    bars = [
        ("repos", data["repos_count"], max(data["repos_count"], 1)),
        ("stars", data["stars"], max(data["stars"], 10)),
        ("followers", data["followers"], max(data["followers"], 10)),
    ]
    bar_svg = []
    for i, (label, val, max_val) in enumerate(bars):
        x = 52 + i * 120
        h = max(14, int((val / max_val) * 96)) if val > 0 else 8
        y = 180 - h
        bar_svg.append(
            f'<rect x="{x}" y="{y}" width="56" height="{h}" rx="3" fill="#e61c24"/>'
            f'<text x="{x+28}" y="{y-8}" text-anchor="middle" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#fff">{val}</text>'
            f'<text x="{x+28}" y="202" text-anchor="middle" font-family="ui-monospace, monospace" font-size="12" fill="#a39393">{label}</text>'
        )

    expanded = []
    for i, (_, pct) in enumerate(data["langs"]):
        expanded.extend([colors[i % len(colors)]] * max(1, pct))
    expanded = (expanded + ["#241414"] * 100)[:100]
    cells = [
        f'<rect x="{460 + (i%10)*14}" y="{66 + (i//10)*14}" width="11" height="11" rx="2" fill="{c}"/>'
        for i, c in enumerate(expanded)
    ]
    legend = [
        f'<rect x="626" y="{68+i*26}" width="10" height="10" rx="2" fill="{colors[i%len(colors)]}"/>'
        f'<text x="644" y="{78+i*26}" font-family="ui-monospace, monospace" font-size="13" fill="#e5e7eb">{esc(name)}</text>'
        f'<text x="845" y="{78+i*26}" text-anchor="end" font-family="ui-monospace, monospace" font-size="13" fill="#a39393">{pct}%</text>'
        for i, (name, pct) in enumerate(data["langs"])
    ]
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="232" viewBox="0 0 880 232">
  <rect width="880" height="232" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">stats</text>
  <rect x="460" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="480" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">languages</text>
  {''.join(bar_svg)}
  {''.join(cells)}
  {''.join(legend)}
</svg>'''
    write_svg("stats_languages.svg", svg)


def build_streak(data):
    cal = data.get("calendar") or {}
    weeks = cal.get("weeks") or []
    total = cal.get("total", 0)
    level_colors = {
        "NONE": "#1b0d0d",
        "FIRST_QUARTILE": "#5e1114",
        "SECOND_QUARTILE": "#9c161b",
        "THIRD_QUARTILE": "#d61e25",
        "FOURTH_QUARTILE": "#ff6b6b",
    }

    rects = []
    if weeks:
        show_weeks = weeks[-52:]
        for w_idx, week in enumerate(show_weeks):
            days = week.get("contributionDays", [])
            for d_idx, day in enumerate(days):
                color = level_colors.get(day.get("contributionLevel", "NONE"), "#1b0d0d")
                x = 76 + w_idx * 13
                y = 84 + d_idx * 13
                rects.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="2" fill="{color}"/>')
    else:
        for w_idx in range(52):
            for d_idx in range(7):
                x = 76 + w_idx * 13
                y = 84 + d_idx * 13
                rects.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="2" fill="#1b0d0d"/>')

    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    month_labels = "".join(
        f'<text x="{82 + i * 56}" y="72" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">{m}</text>'
        for i, m in enumerate(months)
    )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="205" viewBox="0 0 880 205">
  <rect width="880" height="205" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">streak</text>
  {month_labels}
  <text x="32" y="106" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">Mon</text>
  <text x="32" y="132" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">Wed</text>
  <text x="32" y="158" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">Fri</text>
  {''.join(rects)}
  <text x="768" y="76" font-family="ui-monospace, monospace" font-size="18" font-weight="700" fill="#ff2a2a">{total}</text>
  <text x="768" y="94" font-family="ui-monospace, monospace" font-size="11" fill="#a39393">in the last year</text>
  <text x="768" y="132" font-family="ui-monospace, monospace" font-size="12" fill="#8b7373">updated {esc(data['updated'])}</text>
</svg>'''
    write_svg("streak.svg", svg)


def build_projects(data):
    cards = []
    for i, repo in enumerate(data["projects"][:4]):
        col, row = i % 2, i // 2
        x = 28 + col * 418
        y = 66 + row * 124
        name = repo.get("name", "project")
        desc = (repo.get("description") or "No description yet.")[:68]
        lang = repo.get("language") or "Code"
        cards.append(f'''
  <g transform="translate({x},{y})">
    <rect width="406" height="110" rx="12" fill="#140b0b" stroke="#2e1515" stroke-width="1"/>
    <text x="18" y="34" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ff3b3b">{esc(name)}</text>
    <text x="386" y="34" text-anchor="end" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">Public</text>
    <text x="18" y="62" font-family="ui-monospace, monospace" font-size="12" fill="#c4b5b5">{esc(desc)}</text>
    <circle cx="24" cy="90" r="5" fill="#ff2a2a"/>
    <text x="36" y="94" font-family="ui-monospace, monospace" font-size="12" fill="#e5e7eb">{esc(lang)}</text>
  </g>''')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="324" viewBox="0 0 880 324">
  <rect width="880" height="324" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">projects</text>
  <text x="135" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">gh repo list</text>
  {''.join(cards)}
</svg>'''
    write_svg("projects.svg", svg)


def build_footer_push(data):
    total_obj = (data.get("calendar") or {}).get("total") or data["repos_count"]
    blocks = []
    for i in range(30):
        delay = round(i * 0.06, 2)
        fill = "#ff6b6b" if i >= 24 else "#e61c24"
        blocks.append(
            f'<rect x="{28 + i * 24}" y="72" width="18" height="12" rx="2" fill="#2a1212">'
            f'<animate attributeName="fill" values="#2a1212;{fill};{fill}" dur="2.6s" begin="{delay}s" repeatCount="indefinite"/>'
            f'</rect>'
        )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="114" viewBox="0 0 880 114">
  <rect width="880" height="114" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <text x="28" y="36" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ff2a2a">$ <tspan fill="#fff">git push origin main</tspan></text>
  <text x="28" y="56" font-family="ui-monospace, monospace" font-size="12" fill="#8b7373">Writing objects: 100% ({total_obj}/{total_obj}), done.</text>
  {''.join(blocks)}
  <text x="852" y="82" text-anchor="end" font-family="ui-monospace, monospace" font-size="12" fill="#ff3b3b">Everything up-to-date</text>
</svg>'''
    write_svg("footer_push.svg", svg)


# ---------------------------------------------------------------------------
# Combined single-file animated profile (assets/profile.svg)
# Smooth sequential animation (v3): ONE master 18s SMIL timeline. Sections
# appear one after another with slow overlapping ease-in-out fades/rises
# (small staggers, so the sequencing is gentle rather than jumpy), hold,
# then everything fades out together and loops. The header name uses
# pixel assembly: every letter pixel starts at a scattered offset,
# fades in and flies into place, assembling the name.
# ---------------------------------------------------------------------------

MASTER = 18.0
EXIT_START, EXIT_END = 0.94, 0.985
_SPLINE_EASE = "0.42 0 0.58 1"
_SPLINE_LIN = "0 0 1 1"


def _times(start, end):
    """keyTimes for a 6-point window: hold-off, enter, hold, exit, blank."""
    if start <= 0.001:
        return None
    return (0.0, start, end, EXIT_START, EXIT_END, 1.0)


def _anim_pair(start, end, rise=12):
    """Opacity + translateY SMIL animations for entering at start..end (master loop)."""
    if start <= 0.001:
        kt = f"0;{EXIT_START:.3f};{EXIT_END:.3f};1"
        return (
            f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="{kt}" calcMode="spline" '
            f'keySplines="{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}" dur="{MASTER}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="translate" additive="sum" '
            f'values="0 0;0 0;0 {-rise // 2};0 {-rise // 2}" keyTimes="{kt}" calcMode="spline" '
            f'keySplines="{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}" dur="{MASTER}s" repeatCount="indefinite"/>'
        )
    kt = f"0;{start:.3f};{end:.3f};{EXIT_START:.3f};{EXIT_END:.3f};1"
    spl = f"{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}"
    return (
        f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt}" calcMode="spline" '
        f'keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
        f'<animateTransform attributeName="transform" type="translate" additive="sum" '
        f'values="0 {rise};0 {rise};0 0;0 0;0 {-rise // 2};0 {-rise // 2}" keyTimes="{kt}" calcMode="spline" '
        f'keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
    )


def _fade_only(start, end):
    """Opacity-only SMIL animation (for individual cells/bars)."""
    if start <= 0.001:
        return (
            f'<animate attributeName="opacity" values="1;1;0;0" '
            f'keyTimes="0;{EXIT_START:.3f};{EXIT_END:.3f};1" calcMode="spline" '
            f'keySplines="{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}" dur="{MASTER}s" repeatCount="indefinite"/>'
        )
    kt = f"0;{start:.3f};{end:.3f};{EXIT_START:.3f};{EXIT_END:.3f};1"
    spl = f"{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}"
    return (
        f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt}" calcMode="spline" '
        f'keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
    )


def G(start, end, content, rise=12):
    """Wrap content in a group that smoothly fades/rises in during start..end."""
    base = "1" if start <= 0.001 else "0"
    return f'<g opacity="{base}">{_anim_pair(start, end, rise)}{content}</g>'


def _section_header(title, sub="", sub_x=112):
    sub_svg = (
        f'<text x="{sub_x}" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">{esc(sub)}</text>'
        if sub
        else ""
    )
    return (
        '<rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>'
        f'<text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">{esc(title)}</text>'
        + sub_svg
    )


def _scatter_offset(ci, row, y):
    """Deterministic scattered start offset for a name pixel (particle assembly)."""
    n = ci * 73 + row * 131 + 7
    dx = ((n * 37) % 121) - 60
    dy = ((n * 53) % 91) - 45 - 10
    if y + dy < 8:
        dy = 8 - y
    return dx, dy


def combined_banner(data):
    # --- profile image: avatar pixelated into tiny squares, assembling in ---
    cols, rows_n = 39, 25
    zx, zy, zw, zh = 36, 36, 216, 140
    cell_w, cell_h = zw / cols, zh / rows_n
    lum_rows = fetch_avatar_luminance(data)
    cells = []
    if lum_rows:
        sh, sw = len(lum_rows), len(lum_rows[0])
        for r in range(rows_n):
            sy = min(sh - 1, int((r + 0.5) * sh / rows_n))
            for c in range(cols):
                sx = min(sw - 1, int((c + 0.5) * sw / cols))
                lum = lum_rows[sy][sx]
                if lum > 0.90:
                    continue
                if lum < 0.25:
                    fill = "#ff7469"
                elif lum < 0.45:
                    fill = "#e2130f"
                elif lum < 0.65:
                    fill = "#9b0c10"
                elif lum < 0.80:
                    fill = "#56090d"
                else:
                    fill = "#3a0609"
                cells.append((zx + c * cell_w, zy + r * cell_h, fill))
    else:
        import random

        rng = random.Random(42)
        palette = ["#3a0609"] * 7 + ["#56090d"] * 2 + ["#9b0c10", "#b00e10", "#ff7469"]
        for r in range(rows_n):
            for c in range(cols):
                if rng.random() < 0.55:
                    cells.append((zx + c * cell_w, zy + r * cell_h, rng.choice(palette)))
    face_parts = []
    chunk = 10
    for gi in range(0, len(cells), chunk):
        group_idx = gi // chunk
        rects = "".join(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_w - 0.7:.1f}" height="{cell_h - 0.7:.1f}" rx="1" fill="{fill}"/>'
            for x, y, fill in cells[gi:gi + chunk]
        )
        s = 0.008 + group_idx * 0.0012
        face_parts.append(G(s, s + 0.035, rects, rise=10))
    avatar_svg = "".join(face_parts)

    # --- name: pixel assembly (particles fly in and assemble the letters) ---
    glyph_cols = []
    for ch in DISPLAY_NAME.upper():
        glyph = PIXEL_FONT_5X7.get(ch, ["00000"] * 7)
        for c in range(5):
            glyph_cols.append([glyph[r][c] == "1" for r in range(7)])
        glyph_cols.append([False] * 7)
    glyph_cols = glyph_cols[:-1]
    cell, pitch = 15.8, 17.93
    start_x, start_y = 300, 54
    spark_shades = ["#ff5b55", "#e2130f", "#9b0c10", "#56090d", "#e2130f", "#b00e10", "#ff7469"]
    pixel_parts = []
    for ci, column in enumerate(glyph_cols):
        x = start_x + ci * pitch
        for r, lit in enumerate(column):
            if not lit:
                continue
            y = start_y + r * pitch
            dx, dy = _scatter_offset(ci, r, y)
            s = 0.004 + (ci * 0.6 + r) * 0.0025
            e = s + 0.045
            shade = spark_shades[(ci * 13 + r * 7) % len(spark_shades)]
            kt = f"0;{s:.3f};{e:.3f};{EXIT_START:.3f};{EXIT_END:.3f};1"
            spl = f"{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}"
            move = (
                f'<animateTransform attributeName="transform" type="translate" '
                f'values="{dx} {dy};{dx} {dy};0 0;0 0;0 -6;0 -6" keyTimes="{kt}" calcMode="spline" '
                f'keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
            )
            fade = (
                f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt}" calcMode="spline" '
                f'keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
            )
            pixel_parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2.15" fill="{shade}" opacity="0">{move}{fade}</rect>'
            )
    name_svg = "".join(pixel_parts)
    tagline_svg = G(
        0.085,
        0.115,
        f'<text x="{start_x}" y="226" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" '
        f'font-size="15" font-weight="700" fill="#f3f4f6">{esc(TAGLINE)}</text>',
        rise=8,
    )
    return avatar_svg + name_svg + tagline_svg, 248


def combined_about(data):
    names = [p.get("name", "repo") for p in data["projects"]]
    total = (data.get("calendar") or {}).get("total", 0)
    streak_days = data.get("current_streak") or data.get("longest_streak") or 0
    rows = [
        ("2ae9794", f"(HEAD -> main) working on {names[0] if names else 'Nexsus-Downloder'}", "this week", True),
        ("b83fbd9", f"worked on {names[1] if len(names) > 1 else 'my-online-shop'}", "this week", False),
        ("388d6a8", f"worked on {names[2] if len(names) > 2 else 'Deadman-Switch'}", "this week", False),
        ("441fd39", f"made {total} contributions in the last year", str(datetime.now().year), False),
        ("c9073d1", f"kept a {streak_days} day streak going", "today", False),
        ("8e51152", "init: Python developer", "since 2024", False),
    ]
    base = 0.13
    parts = [G(base, base + 0.035, _section_header("about", "git log --graph"))]
    s_line, e_line = base + 0.01, base + 0.07
    kt_line = f"0;{s_line:.3f};{e_line:.3f};{EXIT_START:.3f};{EXIT_END:.3f};1"
    spl_line = f"{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}"
    parts.append(
        f'<line x1="37" y1="80" x2="37" y2="238" stroke="#e61c24" stroke-width="2" opacity="0.7" '
        f'stroke-dasharray="180" stroke-dashoffset="180">'
        f'<animate attributeName="stroke-dashoffset" values="180;180;0;0;180;180" keyTimes="{kt_line}" '
        f'calcMode="spline" keySplines="{spl_line}" dur="{MASTER}s" repeatCount="indefinite"/></line>'
    )
    for i, (sha, msg, when, head) in enumerate(rows):
        y = 76 + i * 33
        stroke = "#ff4d4d" if head else "#e5e7eb"
        marker = (
            f'<rect x="31" y="{y-8}" width="12" height="12" rx="2" fill="none" stroke="#ff2a2a" stroke-width="2"/>'
            if head
            else f'<rect x="31" y="{y-8}" width="12" height="12" rx="2" fill="#e61c24"/>'
        )
        line = (
            marker
            + f'<text x="58" y="{y+2}" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">{esc(sha)}</text>'
            + f'<text x="132" y="{y+2}" font-family="ui-monospace, monospace" font-size="13" font-weight="600" fill="{stroke}">{esc(msg)}</text>'
            + f'<text x="848" y="{y+2}" text-anchor="end" font-family="ui-monospace, monospace" font-size="12" fill="#736666">{esc(when)}</text>'
        )
        s = base + 0.015 + i * 0.014
        parts.append(G(s, s + 0.04, line, rise=8))
    return "".join(parts), 262


ICON_SLUGS = {
    "Python": "python",
    "Rust": "rust",
    "TypeScript": "typescript",
    "HTML": "html5",
    "Java": "openjdk",
    "CSS": "css3",
    "JavaScript": "javascript",
    "Shell": "gnubash",
    "Inno Setup": None,
    "PHP": "php",
}


def combined_stack():
    base = 0.26
    parts = [G(base, base + 0.035, _section_header("stack", f"ls ~/stack | wc -l  {len(STACK_ITEMS)}"))]
    for i, (label, accent, badge) in enumerate(STACK_ITEMS):
        row, col = divmod(i, 8)
        x = 48 + col * 101
        y = 56 + row * 86
        path_d = fetch_icon_path(ICON_SLUGS.get(label))
        if path_d:
            fill = "#e5e7eb" if label in ("Rust", "Shell", "PHP") else accent
            icon = (
                f'<rect x="{x}" y="{y}" width="44" height="44" rx="10" fill="#160c0c" stroke="#2e1515"/>'
                f'<g transform="translate({x+4},{y+4}) scale(1.5)"><path d="{path_d}" fill="{fill}"/></g>'
            )
        else:
            icon = (
                f'<rect x="{x}" y="{y}" width="44" height="44" rx="10" fill="{accent}"/>'
                f'<text x="{x+22}" y="{y+28}" text-anchor="middle" font-family="ui-monospace, monospace" font-size="13" font-weight="700" fill="#0d0808">{esc(badge)}</text>'
            )
        label_svg = (
            f'<text x="{x+22}" y="{y+62}" text-anchor="middle" font-family="ui-monospace, monospace" font-size="11" fill="#e5e7eb">{esc(label)}</text>'
        )
        s = base + 0.01 + i * 0.008
        parts.append(G(s, s + 0.04, icon + label_svg, rise=10))
    return "".join(parts), 190


def combined_stats(data):
    colors = ["#e61c24", "#d9d9d9", "#e06c6c", "#8f1d21", "#5c4a4a"]
    bars = [
        ("commits", data.get("commits_total") or 0),
        ("PRs", data.get("prs") or 0),
        ("issues", data.get("issues") or 0),
        ("stars", data.get("stars") or 0),
        ("repos", data.get("repos_count") or 0),
    ]
    vmax = max(v for _, v in bars) or 1
    base_y = 196
    base = 0.37
    header = (
        _section_header("stats", "log scale")
        + '<rect x="460" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>'
        + '<text x="480" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">languages</text>'
    )
    parts = [G(base, base + 0.035, header)]
    for i, (label, val) in enumerate(bars):
        h = 6 if val <= 0 else max(12, int(12 + (math.log10(val + 1) / math.log10(vmax + 1)) * 104))
        x = 52 + i * 78
        s = base + 0.015 + i * 0.012
        e = s + 0.05
        kt = f"0;{s:.3f};{e:.3f};{EXIT_START:.3f};{EXIT_END:.3f};1"
        spl = f"{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN};{_SPLINE_EASE};{_SPLINE_LIN}"
        grow_h = (
            f'<animate attributeName="height" values="0;0;{h};{h};0;0" keyTimes="{kt}" calcMode="spline" '
            f'keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
        )
        grow_y = (
            f'<animate attributeName="y" values="{base_y};{base_y};{base_y-h};{base_y-h};{base_y};{base_y}" keyTimes="{kt}" '
            f'calcMode="spline" keySplines="{spl}" dur="{MASTER}s" repeatCount="indefinite"/>'
        )
        parts.append(f'<rect x="{x}" y="{base_y-h}" width="48" height="{h}" rx="3" fill="url(#combinedBarStripes)">{grow_h}{grow_y}</rect>')
        parts.append(
            G(s + 0.02, e, f'<text x="{x+24}" y="{base_y-h-8}" text-anchor="middle" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#fff">{val}</text>', rise=6)
        )
        parts.append(
            G(s + 0.03, e + 0.01, f'<text x="{x+24}" y="{base_y+20}" text-anchor="middle" font-family="ui-monospace, monospace" font-size="12" fill="#a39393">{label}</text>', rise=6)
        )

    expanded = []
    for i, (_, pct) in enumerate(data["langs"]):
        expanded.extend([colors[i % len(colors)]] * max(1, pct))
    expanded = (expanded + ["#241414"] * 100)[:100]
    for i, c in enumerate(expanded):
        x = 460 + (i % 10) * 13
        y = 62 + (i // 10) * 13
        s = base + 0.03 + i * 0.0006
        parts.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="2" fill="{c}" opacity="0">{_fade_only(s, s + 0.03)}</rect>')
    for i, (name, pct) in enumerate(data["langs"]):
        s = base + 0.095 + i * 0.008
        legend = (
            f'<rect x="612" y="{64+i*26}" width="10" height="10" rx="2" fill="{colors[i%len(colors)]}"/>'
            f'<text x="630" y="{74+i*26}" font-family="ui-monospace, monospace" font-size="13" fill="#e5e7eb">{esc(name)}</text>'
            f'<text x="845" y="{74+i*26}" text-anchor="end" font-family="ui-monospace, monospace" font-size="13" fill="#a39393">{pct}%</text>'
        )
        parts.append(G(s, s + 0.035, legend, rise=6))
    return "".join(parts), 232


def combined_streak(data):
    cal = data.get("calendar") or {}
    weeks = cal.get("weeks") or []
    total = cal.get("total", 0)
    level_colors = {
        "NONE": "#1b0d0d",
        "FIRST_QUARTILE": "#5e1114",
        "SECOND_QUARTILE": "#9c161b",
        "THIRD_QUARTILE": "#d61e25",
        "FOURTH_QUARTILE": "#ff6b6b",
    }
    base = 0.52
    parts = [G(base, base + 0.035, _section_header("streak"))]
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    parts.append(
        G(
            base + 0.005,
            base + 0.04,
            "".join(
                f'<text x="{82 + i * 47}" y="64" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">{m}</text>'
                for i, m in enumerate(months)
            ),
            rise=6,
        )
    )
    show_weeks = weeks[-52:] if weeks else [{}] * 52
    for w_idx in range(52):
        days = (show_weeks[w_idx].get("contributionDays", []) if w_idx < len(show_weeks) else [])
        for d_idx in range(7):
            color = "#1b0d0d"
            if d_idx < len(days):
                color = level_colors.get(days[d_idx].get("contributionLevel", "NONE"), "#1b0d0d")
            x = 76 + w_idx * 11
            y = 76 + d_idx * 11
            s = base + 0.01 + w_idx * 0.0012
            parts.append(f'<rect x="{x}" y="{y}" width="9" height="9" rx="2" fill="{color}" opacity="0">{_fade_only(s, s + 0.03)}</rect>')
    current = data.get("current_streak") or 0
    longest = data.get("longest_streak") or 0
    cur_rng, long_rng = streak_ranges(data)
    stats_text = (
        f'<text x="676" y="96" font-family="ui-monospace, monospace" font-size="20" font-weight="700" fill="#ff2a2a">{total}</text>'
        f'<text x="676" y="114" font-family="ui-monospace, monospace" font-size="11" fill="#a39393">in the last year</text>'
        f'<text x="676" y="146" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">{current} days</text>'
        f'<text x="676" y="162" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">current streak</text>'
        + (f'<text x="676" y="178" font-family="ui-monospace, monospace" font-size="11" fill="#736666">{esc(cur_rng)}</text>' if cur_rng else "")
        + f'<text x="676" y="204" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#fff">{longest} days</text>'
        f'<text x="676" y="220" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">longest streak</text>'
        + (f'<text x="676" y="236" font-family="ui-monospace, monospace" font-size="11" fill="#736666">{esc(long_rng)}</text>' if long_rng else "")
    )
    parts.append(G(base + 0.07, base + 0.105, stats_text))
    return "".join(parts), 248


def combined_projects(data):
    import textwrap

    base = 0.66
    projects_header = (
        '<rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>'
        '<text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">projects</text>'
        '<text x="140" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">gh repo list</text>'
    )
    parts = [G(base, base + 0.035, projects_header)]
    for i, repo in enumerate(data["projects"][:4]):
        col, row = i % 2, i // 2
        x = 28 + col * 418
        y = 54 + row * 118
        name = repo.get("name", "project")
        desc = (repo.get("description") or "No description yet.")
        lang = repo.get("language") or "Code"
        stars = repo.get("stargazers_count", 0)
        lines = textwrap.wrap(desc, 48)[:2] or [""]
        desc_svg = "".join(
            f'<text x="18" y="{60 + li*17}" font-family="ui-monospace, monospace" font-size="12" fill="#c4b5b5">{esc(line)}</text>'
            for li, line in enumerate(lines)
        )
        stars_svg = (
            f'<text x="386" y="92" text-anchor="end" font-family="ui-monospace, monospace" font-size="12" fill="#ff6b6b">★ {stars}</text>'
            if stars
            else ""
        )
        card_inner = f'''
    <rect width="406" height="104" rx="12" fill="#140b0b" stroke="#2e1515" stroke-width="1"/>
    <text x="18" y="34" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ff3b3b">{esc(name)}</text>
    <text x="386" y="34" text-anchor="end" font-family="ui-monospace, monospace" font-size="11" fill="#8b7373">Public</text>
    {desc_svg}
    <circle cx="24" cy="92" r="5" fill="#ff2a2a"/>
    <text x="36" y="96" font-family="ui-monospace, monospace" font-size="12" fill="#e5e7eb">{esc(lang)}</text>
    {stars_svg}'''
        s = base + 0.015 + i * 0.018
        parts.append(f'<g transform="translate({x},{y})">{G(s, s + 0.045, card_inner, rise=14)}</g>')
    return "".join(parts), 290


def combined_footer(data):
    total_obj = (data.get("calendar") or {}).get("total") or data["repos_count"]
    base = 0.83
    parts = []
    gh_path = fetch_icon_path("github")
    gh_icon = ""
    if gh_path:
        gh_icon = f'<g transform="translate(398,2) scale(0.9)"><path d="{gh_path}" fill="#e5e7eb"/></g>'
    parts.append(
        G(
            base,
            base + 0.035,
            gh_icon
            + '<text x="432" y="24" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#f3f4f6">GitHub</text>',
            rise=6,
        )
    )
    head = (
        '<text x="28" y="62" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ff2a2a">$ <tspan fill="#fff">git push origin main</tspan></text>'
        f'<text x="28" y="82" font-family="ui-monospace, monospace" font-size="12" fill="#8b7373">Writing objects: 100% ({total_obj}/{total_obj}), done.</text>'
    )
    parts.append(G(base + 0.01, base + 0.045, head, rise=8))
    for i in range(32):
        fill = "#ff6b6b" if i >= 26 else "#e61c24"
        s = base + 0.02 + i * 0.0015
        parts.append(f'<rect x="{28 + i * 17}" y="96" width="14" height="12" rx="2" fill="{fill}" opacity="0">{_fade_only(s, s + 0.03)}</rect>')
    parts.append(
        G(base + 0.07, base + 0.1, '<text x="852" y="106" text-anchor="end" font-family="ui-monospace, monospace" font-size="12" fill="#ff3b3b">Everything up-to-date</text>', rise=6)
    )
    return "".join(parts), 122


def build_combined_profile(data):
    sections = [
        combined_banner(data),
        combined_about(data),
        combined_stack(),
        combined_stats(data),
        combined_streak(data),
        combined_projects(data),
        combined_footer(data),
    ]
    pad, gap = 14, 16
    total_h = pad * 2 + sum(h for _, h in sections) + gap * (len(sections) - 1)
    defs = (
        '<defs><pattern id="combinedBarStripes" width="48" height="7" patternUnits="userSpaceOnUse">'
        '<rect width="48" height="7" fill="#e61c24"/><rect y="5" width="48" height="2" fill="#7d0d12"/>'
        "</pattern></defs>"
    )
    body = []
    y = pad
    for content, h in sections:
        body.append(f'<g transform="translate(0,{y})">{content}</g>')
        y += h + gap
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{total_h}" viewBox="0 0 880 {total_h}">\n'
        f'  <rect width="880" height="{total_h}" rx="16" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>\n'
        f"  {defs}\n"
        + "\n".join(body)
        + "\n</svg>"
    )
    write_svg("profile.svg", svg)



def decode_png_luminance(data):
    """Minimal pure-stdlib PNG decoder (8-bit gray/RGB/RGBA). Returns rows of luminance 0..1 or None."""
    import struct
    import zlib

    try:
        if not data.startswith(b"\x89PNG"):
            return None
        pos, idat, w, h, bitdepth, colortype, interlace = 8, b"", 0, 0, 8, 2, 0
        while pos < len(data):
            length = struct.unpack(">I", data[pos:pos + 4])[0]
            ctype = data[pos + 4:pos + 8]
            chunk = data[pos + 8:pos + 8 + length]
            if ctype == b"IHDR":
                w, h, bitdepth, colortype, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunk)
            elif ctype == b"IDAT":
                idat += chunk
            elif ctype == b"IEND":
                break
            pos += 12 + length
        if interlace or bitdepth != 8 or colortype not in (0, 2, 6):
            return None
        bpp = {0: 1, 2: 3, 6: 4}[colortype]
        raw = zlib.decompress(idat)
        stride = w * bpp
        rows, prev = [], bytearray(stride)
        p = 0
        for _y in range(h):
            ftype = raw[p]
            p += 1
            line = bytearray(raw[p:p + stride])
            p += stride
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if ftype == 1:
                    line[i] = (line[i] + a) & 0xFF
                elif ftype == 2:
                    line[i] = (line[i] + b) & 0xFF
                elif ftype == 3:
                    line[i] = (line[i] + (a + b) // 2) & 0xFF
                elif ftype == 4:
                    pp = a + b - c
                    pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                    pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                    line[i] = (line[i] + pr) & 0xFF
            prev = line
            if bpp == 1:
                rows.append([v / 255.0 for v in line])
            elif bpp == 3:
                rows.append([(line[i] * 0.299 + line[i + 1] * 0.587 + line[i + 2] * 0.114) / 255.0
                             for i in range(0, stride, 3)])
            else:
                rows.append([(line[i] * 0.299 + line[i + 1] * 0.587 + line[i + 2] * 0.114) / 255.0
                             for i in range(0, stride, 4)])
        return rows
    except Exception:
        return None

def fetch_avatar_luminance(data):
    url = data.get("avatar_url") or ""
    candidates = []
    if url:
        candidates.append(url + ("&size=84" if "?" in url else "?size=84"))
    uri = data.get("avatar_uri") or ""
    if uri.startswith("data:"):
        candidates.append(None)
    for cand in candidates:
        try:
            if cand is None:
                raw = base64.b64decode(uri.split(",", 1)[1])
            else:
                req = urllib.request.Request(cand, headers={"User-Agent": f"{USERNAME}-profile-generator"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw = resp.read()
            rows = decode_png_luminance(raw)
            if rows:
                return rows
        except Exception:
            continue
    return None

def streak_ranges(data):
    cal = data.get("calendar") or {}
    days = []
    for week in cal.get("weeks") or []:
        for d in week.get("contributionDays", []):
            days.append((d.get("date", ""), int(d.get("contributionCount", 0))))
    days.sort()

    def fmt(iso):
        try:
            dt = datetime.strptime(iso, "%Y-%m-%d")
            return dt.strftime("%b %-d")
        except Exception:
            return iso

    longest = (None, None)
    run_start, run_len, best_len = None, 0, 0
    cur_start = None
    for date, count in days:
        if count > 0:
            if run_len == 0:
                run_start = date
            run_len += 1
            if run_len > best_len:
                best_len, longest = run_len, (run_start, date)
        else:
            run_len = 0
    current = (None, None)
    idx = len(days) - 1
    if idx >= 0 and days[idx][1] == 0:
        idx -= 1
    end = days[idx][0] if idx >= 0 else None
    start = end
    while idx >= 0 and days[idx][1] > 0:
        start = days[idx][0]
        idx -= 1
    if end:
        current = (start, end)
    def rng(pair):
        return f"{fmt(pair[0])} - {fmt(pair[1])}" if pair[0] else ""
    return rng(current), rng(longest)


if __name__ == "__main__":
    data = fetch_profile_data()
    build_banner(data)
    build_about_log(data)
    build_stack()
    build_stats_and_langs(data)
    build_streak(data)
    build_projects(data)
    build_footer_push(data)
    build_combined_profile(data)
    print("Generated all 7 SVGs + assets/profile.svg (combined 10s loop)")

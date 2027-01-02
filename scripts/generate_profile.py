import base64
import json
import os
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
    avatar_uri = load_avatar_data_uri(
        (gql or {}).get("avatar_url") or user.get("avatar_url", "")
    )

    return {
        "repos_count": user.get("public_repos", len(public_repos)),
        "stars": sum(r.get("stargazers_count", 0) for r in public_repos),
        "followers": user.get("followers", 0),
        "avatar_uri": avatar_uri,
        "langs": lang_pcts or [("Python", 49), ("Rust", 27), ("TypeScript", 14), ("HTML", 6), ("Java", 4)],
        "projects": public_repos[:4],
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
    rows = [
        ("2ae9794", f"(HEAD -> main) working on {names[0] if names else 'Nexsus-Downloder'}", "this week", True),
        ("b83fbd9", f"worked on {names[1] if len(names) > 1 else 'my-online-shop'}", "this week", False),
        ("388d6a8", f"worked on {names[2] if len(names) > 2 else 'DevLens'}", "this week", False),
        ("aa5c85f", f"tracked {data['repos_count']} public repositories", data["updated"], False),
        ("8e53152", "init: Python & systems developer", "since 2024", False),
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
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="245" viewBox="0 0 880 245">
  <rect width="880" height="245" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">about</text>
  <text x="112" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">git log --graph</text>
  <line x1="37" y1="80" x2="37" y2="212" stroke="#e61c24" stroke-width="2" opacity="0.7"/>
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


if __name__ == "__main__":
    data = fetch_profile_data()
    build_banner(data)
    build_about_log(data)
    build_stack()
    build_stats_and_langs(data)
    build_streak(data)
    build_projects(data)
    build_footer_push(data)
    print("Generated all 7 SVGs in ./assets")

import os
import json
import urllib.request
from datetime import datetime, timezone

USERNAME = os.getenv("GITHUB_USERNAME", "byt3sh4d0w")
TOKEN = os.getenv("GITHUB_TOKEN", "")
ASSETS_DIR = "assets"
os.makedirs(ASSETS_DIR, exist_ok=True)


def gh_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_profile_data():
    user = gh_get(f"https://api.github.com/users/{USERNAME}")
    repos = gh_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=updated")
    public_repos = [r for r in repos if not r.get("fork")]

    total_stars = sum(r.get("stargazers_count", 0) for r in public_repos)
    lang_counts = {}
    for r in public_repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    total_lang = sum(lang_counts.values()) or 1
    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    lang_pcts = [(name, round(count * 100 / total_lang)) for name, count in top_langs]

    recent_repos = [r["name"] for r in public_repos[:4]]
    return {
        "repos_count": user.get("public_repos", len(public_repos)),
        "stars": total_stars,
        "followers": user.get("followers", 0),
        "langs": lang_pcts or [("Python", 50), ("JavaScript", 30), ("HTML", 20)],
        "recent_repos": recent_repos or ["project-alpha", "api-backend"],
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }


def write_svg(filename, content):
    path = os.path.join(ASSETS_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def build_banner():
    # Simple animated red pixel grid + tagline
    pixels = []
    for row in range(6):
        for col in range(26):
            delay = round(((row * 3 + col) % 12) * 0.18, 2)
            opacity_hi = 0.95 if (row + col) % 3 == 0 else 0.55
            x = 24 + col * 32
            y = 22 + row * 20
            pixels.append(
                f'<rect x="{x}" y="{y}" width="24" height="14" rx="2" fill="#e61c24" opacity="0.18">'
                f'<animate attributeName="opacity" values="0.12;{opacity_hi};0.18;0.12" '
                f'dur="3.6s" begin="{delay}s" repeatCount="indefinite"/></rect>'
            )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="200" viewBox="0 0 880 200">
  <rect width="880" height="200" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  {''.join(pixels)}
  <rect x="0" y="140" width="880" height="60" rx="14" fill="#0d0808" opacity="0.88"/>
  <text x="44" y="176" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="16" font-weight="700" fill="#f3f4f6">
    if it runs, I can break it. if it's broken, I can fix it.
  </text>
  <rect x="572" y="160" width="9" height="18" fill="#ff2a2a">
    <animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/>
  </rect>
</svg>'''
    write_svg("banner.svg", svg)


def build_about_log(data):
    repos = data["recent_repos"]
    rows = [
        ("2ae9794", "(HEAD -&gt; main) working on " + (repos[0] if len(repos) > 0 else "backend-api"), "this week", True),
        ("b83fbd9", "worked on " + (repos[1] if len(repos) > 1 else "cli-tool"), "recent", False),
        ("388d6a8", "worked on " + (repos[2] if len(repos) > 2 else "web-app"), "recent", False),
        ("4fa6c96", f"tracking {data['repos_count']} public repositories", data["updated"], False),
        ("8e53152", "init: Python &amp; backend developer", "since 2024", False),
    ]

    nodes = []
    for i, (sha, msg, when, is_head) in enumerate(rows):
        y = 74 + i * 34
        delay = round(i * 0.25, 2)
        dot = (
            f'<rect x="31" y="{y - 8}" width="12" height="12" rx="2" fill="none" stroke="#ff2a2a" stroke-width="2"/>'
            if is_head
            else f'<rect x="31" y="{y - 8}" width="12" height="12" rx="2" fill="#e61c24"/>'
        )
        nodes.append(f'''
  <g opacity="0">
    <animate attributeName="opacity" from="0" to="1" dur="0.45s" begin="{delay}s" fill="freeze"/>
    {dot}
    <text x="58" y="{y + 2}" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">{sha}</text>
    <text x="132" y="{y + 2}" font-family="ui-monospace, monospace" font-size="13" font-weight="600" fill="{'#ff4d4d' if is_head else '#e5e7eb'}">{msg}</text>
    <text x="840" y="{y + 2}" text-anchor="end" font-family="ui-monospace, monospace" font-size="12" fill="#736666">{when}</text>
  </g>''')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="240" viewBox="0 0 880 240">
  <rect width="880" height="240" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">about</text>
  <text x="110" y="35" font-family="ui-monospace, monospace" font-size="13" fill="#8b7373">git log --graph</text>
  <line x1="37" y1="78" x2="37" y2="210" stroke="#e61c24" stroke-width="2" opacity="0.7"/>
  {''.join(nodes)}
</svg>'''
    write_svg("about_log.svg", svg)


def build_stats_and_langs(data):
    colors = ["#e61c24", "#d9d9d9", "#e06c6c", "#8f1d21", "#5c4a4a"]
    bars = [
        ("repos", data["repos_count"], max(data["repos_count"], 1)),
        ("stars", data["stars"], max(data["stars"], 10)),
        ("followers", data["followers"], max(data["followers"], 10)),
    ]

    bar_svg = []
    for idx, (label, val, max_val) in enumerate(bars):
        x = 48 + idx * 120
        height = max(14, int((val / max_val) * 90)) if val > 0 else 6
        y = 178 - height
        bar_svg.append(f'''
  <rect x="{x}" y="178" width="56" height="0" rx="3" fill="#e61c24">
    <animate attributeName="y" from="178" to="{y}" dur="0.7s" begin="{idx * 0.15}s" fill="freeze"/>
    <animate attributeName="height" from="0" to="{height}" dur="0.7s" begin="{idx * 0.15}s" fill="freeze"/>
  </rect>
  <text x="{x + 28}" y="{y - 8}" text-anchor="middle" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#ffffff">{val}</text>
  <text x="{x + 28}" y="198" text-anchor="middle" font-family="ui-monospace, monospace" font-size="12" fill="#a39393">{label}</text>''')

    # 10x10 language waffle grid
    cells = []
    expanded = []
    for i, (name, pct) in enumerate(data["langs"]):
        expanded.extend([colors[i % len(colors)]] * max(1, pct))
    expanded = (expanded + ["#241414"] * 100)[:100]

    for i, color in enumerate(expanded):
        r, c = divmod(i, 10)
        cells.append(
            f'<rect x="{460 + c * 14}" y="{64 + r * 14}" width="11" height="11" rx="2" fill="{color}"/>'
        )

    legend = []
    for i, (name, pct) in enumerate(data["langs"]):
        y = 76 + i * 26
        c = colors[i % len(colors)]
        legend.append(
            f'<rect x="626" y="{y - 10}" width="10" height="10" rx="2" fill="{c}"/>'
            f'<text x="644" y="{y}" font-family="ui-monospace, monospace" font-size="13" fill="#e5e7eb">{name}</text>'
            f'<text x="840" y="{y}" text-anchor="end" font-family="ui-monospace, monospace" font-size="13" fill="#a39393">{pct}%</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="230" viewBox="0 0 880 230">
  <rect width="880" height="230" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <rect x="28" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="48" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">stats</text>
  <rect x="460" y="24" width="12" height="12" rx="2" fill="#ff2a2a"/>
  <text x="480" y="35" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ffffff">languages</text>
  {''.join(bar_svg)}
  {''.join(cells)}
  {''.join(legend)}
</svg>'''
    write_svg("stats_languages.svg", svg)


def build_footer_push(data):
    blocks = []
    for i in range(28):
        delay = round(i * 0.08, 2)
        blocks.append(
            f'<rect x="{30 + i * 29}" y="72" width="21" height="12" rx="2" fill="#2a1212">'
            f'<animate attributeName="fill" values="#2a1212;#e61c24;#e61c24" dur="2.8s" begin="{delay}s" repeatCount="indefinite"/>'
            f'</rect>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="110" viewBox="0 0 880 110">
  <rect width="880" height="110" rx="14" fill="#0d0808" stroke="#2a1212" stroke-width="1.5"/>
  <text x="30" y="38" font-family="ui-monospace, monospace" font-size="15" font-weight="700" fill="#ff2a2a">$ <tspan fill="#ffffff">git push origin main</tspan></text>
  <text x="30" y="58" font-family="ui-monospace, monospace" font-size="12" fill="#8b7373">Writing objects: 100% ({data['repos_count']} repos), done. Updated {data['updated']}</text>
  {''.join(blocks)}
</svg>'''
    write_svg("footer_push.svg", svg)


if __name__ == "__main__":
    profile = fetch_profile_data()
    build_banner()
    build_about_log(profile)
    build_stats_and_langs(profile)
    build_footer_push(profile)
    print(f"Generated SVGs in ./{ASSETS_DIR} for {USERNAME}")

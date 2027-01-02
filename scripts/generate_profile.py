        lines.append(line)
    if len(lines) == 2 and len(" ".join(words)) > len(" ".join(lines)):
        lines[-1] = lines[-1][:50].rstrip() + "…"
    for i, text_line in enumerate(lines[:2]):
        s += f'<text x="18" y="82" dy="{i*15}" fill="#a69b9e" font-family="monospace" font-size="9">{esc(text_line[:58])}</text>'
    s += f'<text x="18" y="129" fill="#ff666b" font-family="monospace" font-size="9">{esc(str(lang).upper()[:18])}</text>'
    s += f'<text x="400" y="129" fill="#9a9294" font-family="monospace" font-size="9" text-anchor="end">★ {stars}</text>'
    return s


def build_footer():
    s = svg_start(880, 114, "Profile generator footer")
    s += '<rect x="1" y="1" width="878" height="112" rx="9" fill="#0b0b0d" stroke="#342126"/>'
    s += '<text x="22" y="32" fill="#ff555b" font-family="monospace" font-size="10" letter-spacing="2">// PROFILE STATUS</text>'
    s += '<text x="22" y="61" fill="#c9bec1" font-family="monospace" font-size="12">$ profile --render --theme red-squares</text>'
    s += '<text x="22" y="84" fill="#82777a" font-family="monospace" font-size="10">Generated from public GitHub profile data.</text>'
    s += '<rect x="490" y="51" width="7" height="15" fill="#ff3038"><animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></rect>'
    return s


def main():
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", USERNAME):
        raise SystemExit("Invalid GITHUB_USERNAME")
    print(f"Fetching public GitHub data for {USERNAME}...")
    data = collect_data()
    outputs = {
        "banner.svg": build_banner(data),
        "about_log.svg": build_about(data),
        "stack.svg": build_stack(),
        "stats_languages.svg": build_stats(data),
        "streak.svg": build_streak(data),
        "projects_title.svg": build_projects_title(),
        "footer_push.svg": build_footer(),
    }
    for i in range(MAX_PROJECTS):
        repo = data["featured"][i] if i < len(data["featured"]) else {"name": "No public repository", "description": "No additional featured repository found."}
        outputs[f"project_{i+1}.svg"] = build_project_card(repo, i + 1)
    for filename, content in outputs.items():
        write_svg(filename, content)
    print(f"Done. Generated {len(outputs)} SVG files in {ASSETS}/")
    print(f"Language byte totals sampled from {data['language_sampled']} repositories.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

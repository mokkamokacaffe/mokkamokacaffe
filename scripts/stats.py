"""Refresh the public profile card using GitHub CLI. Requires Python 3.10+."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
import subprocess

USER = "mokkamokacaffe"
PROJECT = f"repos/{USER}/Kerosene-Setup"
INSTALLER = "ACDevkit/Kerosene-Installer"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def count(query):
    result = api(f"search/issues?q=author:{USER}+is:public+{query}&per_page=1")
    if result["incomplete_results"]:
        raise RuntimeError("Incomplete GitHub search")
    return result["total_count"]


user = api(f"users/{USER}")
repos, followers = user["public_repos"], user["followers"]
prs, opened, issues = count("is:pr"), count("is:pr+is:open"), count("is:issue")
release = api(PROJECT + "/releases/latest")
tag = release["tag_name"]
if opened > prs:
    raise RuntimeError("Inconsistent pull request counts")


def pages(path):
    return json.loads(subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", f"{path}?per_page=100"]
    ))


def release_downloads():
    sources = {INSTALLER}
    for page in pages(f"users/{USER}/repos"):
        for repo in page:
            if repo["disabled"] or repo["private"] or repo["owner"]["login"] != USER:
                continue
            sources.add(repo["full_name"])

    total_downloads = 0
    for source in sorted(sources):
        subtotal = sum(
            asset["download_count"]
            for releases in pages(f"repos/{source}/releases")
            for item in releases if not item["draft"]
            for asset in item["assets"]
        )
        if subtotal:
            print(f"{source}: {subtotal} release asset downloads")
        total_downloads += subtotal
    return total_downloads


downloads = release_downloads()
languages = sorted(api(PROJECT + "/languages").items(), key=lambda pair: -pair[1])
total = sum(n for _, n in languages)
if not total:
    raise RuntimeError("No language data")
if len(languages) > 5:
    languages = languages[:4] + [("Other", sum(n for _, n in languages[4:]))]

pink, cyan, dim, white = "#ff65ac", "#5de9ff", "#babed4", "#f6f4ff"
palette = [cyan, pink, "#c3a2ff", "#ffc16b", "#85ffc1"]
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1720" height="504" viewBox="0 0 860 252" font-family="Segoe UI,Arial,sans-serif">']


def box(x, y, width, height):
    svg.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="10" fill="#0c1021" stroke="#353654"/>')


def text(x, y, value, color=white, size=15, weight=600, anchor="start"):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


box(1, 1, 421, 156)
box(436, 1, 423, 156)
text(20, 32, "Kerosene Setup", pink, 19)
text(275, 31, "BY CODE SIZE", dim, 12)
pos = 20
for i, (lang, size) in enumerate(languages):
    width = 382 * size / total
    color = palette[i]
    x, y = 21 + i % 2 * 202, 86 + i // 2 * 25
    svg.append(f'<rect x="{pos:.2f}" y="49" width="{width:.2f}" height="10" fill="{color}"/>')
    svg.append(f'<rect x="{x}" y="{y-9}" width="8" height="8" fill="{color}"/>')
    text(x + 17, y, lang[:13], white, 14)
    text(x + 123, y, f"{size/total:.1%}", dim, 14, 400)
    pos += width

text(456, 32, "Public activity", pink, 19)
for i, (label, value) in enumerate([("Repositories", repos), ("Pull requests", prs), ("Issues opened", issues)]):
    text(457, 69 + i * 31, label, dim, 15, 400)
    text(628, 69 + i * 31, value, white, 17)
for pct, color in [(100, "#333453"), (100 * opened / max(prs, 1), cyan)]:
    svg.append(f'<circle cx="764" cy="77" r="47" fill="none" stroke="{color}" stroke-width="6" pathLength="100" stroke-dasharray="{pct:.2f} 100" transform="rotate(-90 764 77)"/>')
text(764, 81, f"{opened} / {prs}", white, 20, 700, "middle")
text(764, 100, "PRs open", dim, 12, 600, "middle")
icons = ["M0 -12 L12 0 0 12 -12 0Z", "M-2 -12 H2 V3 H9 L0 13 -9 3 H-2Z",
         "M0 -13 L4 -4 14 -4 6 2 9 12 0 6 -9 12 -6 2 -14 -4 -4 -4Z"]
for i, (value, label, color) in enumerate([(tag, "Setup release", pink), (f"{downloads:,}", "Releases Downloaded", cyan), (followers, "Followers", palette[2])]):
    x = 1 + 291 * i
    box(x, 170, 276, 80)
    svg.append(f'<g transform="translate({x+42} 210)"><path d="M0 -24 L21 -12 21 12 0 24 -21 12 -21 -12Z" stroke="{color}" fill="none"/><path d="{icons[i]}" fill="{color}"/></g>')
    text(x + 85, 208, str(value)[:14], color, 22 if len(str(value)) < 10 else 16)
    text(x + 85, 230, label, dim, 14, 400)
svg.append("</svg>")
alt = (f"{repos} public repositories, {prs} PRs ({opened} open), {issues} issues, "
       f"{downloads:,} public release asset downloads including {INSTALLER}, {followers} followers.")
card = "\n".join(svg) + "\n"
version = sha256(card.encode("utf8")).hexdigest()[:12]
filename = f"assets/stats-{version}.svg"
readme = Path("README.md")
body = readme.read_text(encoding="utf8")
matches = list(re.finditer(r'<img src="(assets/stats(?:-[a-f0-9]{12})?\.svg)(?:\?v=[a-f0-9]+)?"[^>]*>', body))
if len(matches) != 1:
    raise RuntimeError("Expected one stats card")
match = matches[0]
previous = match.group(1)
image = f'<img src="{filename}" width="100%" alt="{escape(alt)}">'
Path(filename).write_bytes(card.encode("utf8"))
readme.write_text(body[:match.start()] + image + body[match.end():], encoding="utf8")
if previous != filename:
    Path(previous).unlink(missing_ok=True)
print(alt)

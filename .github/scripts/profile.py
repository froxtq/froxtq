"""Builds assets/profile.svg and assets/shooter.svg from real GitHub data."""
import io, json, os, re, urllib.request, datetime
from html import escape, unescape
from PIL import Image, ImageOps

LOGIN = os.environ.get("LOGIN", "froxtq")
BG, LINE, DIM, FG = "#121212", "#3a3a3a", "#8a8a8a", "#f0f0f0"
MONO = "Menlo,Consolas,'DejaVu Sans Mono',monospace"
SERIF = "Georgia,'Times New Roman',serif"

QUERY = """query($login:String!,$after:String){ user(login:$login){
 avatarUrl(size:160) followers{totalCount}
 repositories(ownerAffiliations:OWNER,isFork:false,first:100,after:$after){
  totalCount pageInfo{hasNextPage endCursor}
  nodes{name isPrivate stargazerCount languages(first:20){edges{size node{name}}}}}
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{weekday contributionCount contributionLevel}}}}}}"""

def fetch():
    after, repos, user = None, [], None
    while True:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            json.dumps({"query": QUERY, "variables": {"login": LOGIN, "after": after}}).encode(),
            {"Authorization": "bearer " + os.environ["GH_TOKEN"]})
        data = json.load(urllib.request.urlopen(req))
        if data.get("errors"):
            raise SystemExit(data["errors"])
        user = data["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return user, repos
        after = page["pageInfo"]["endCursor"]

VERCEL = "https://github-readme-stats-mu-ten-76.vercel.app/api/top-langs/"

def vercel_langs():
    """Language names, largest first, read from the self-hosted card (it sees private repos)."""
    url = f"{VERCEL}?username={LOGIN}&layout=compact&langs_count=8&exclude_repo={LOGIN}"
    try:
        svg = urllib.request.urlopen(url, timeout=30).read().decode()
    except OSError as e:
        print("Vercel unavailable:", e)
        return []
    found = re.findall(r'data-testid="lang-name"[^>]*>\s*(.+?)\s+([\d.]+)%', svg)
    print("Vercel languages:", found)
    return [unescape(n) for n, p in sorted(found, key=lambda f: -float(f[1]))]

def vercel_stats():
    """Totals from the self-hosted stats card (counts private repos too)."""
    url = VERCEL.replace("top-langs/", "") + f"?username={LOGIN}&count_private=true&include_all_commits=true&show_icons=true"
    try:
        svg = urllib.request.urlopen(url, timeout=30).read().decode()
    except OSError as e:
        print("Vercel stats unavailable:", e)
        return {}
    found = {k: unescape(v).strip() for k, v in re.findall(r'data-testid="(stars|commits|prs|issues|contribs)"[^>]*>([^<]+)<', svg)}
    print("Vercel stats:", found)
    return found

def text(x, y, s, size=13, fill=DIM, anchor="start", font=MONO, extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')

def rule(x1, y, x2, w=1):
    return f'<path d="M{x1} {y}H{x2}" stroke="{LINE}" stroke-width="{w}"/>'

def portrait(url, x, y, size):
    img = Image.open(io.BytesIO(urllib.request.urlopen(url).read())).convert("L")
    img = ImageOps.autocontrast(img.resize((40, 40)))
    step = size / 40
    return "".join(
        f'<circle cx="{x+(i+.5)*step:.1f}" cy="{y+(j+.5)*step:.1f}" r="{img.getpixel((i,j))/255*step*.6:.2f}" fill="{FG}"/>'
        for j in range(40) for i in range(40) if img.getpixel((i, j)) > 25)

def profile(user, repos):
    own = [r for r in repos if r["name"].lower() != LOGIN.lower()]
    langs = {}
    for r in own:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    top = vercel_langs() or sorted(langs, key=langs.get, reverse=True)
    private = sum(r["isPrivate"] for r in repos)
    count = f"{len(repos)-private} public" + (f" + {private} private" if private else "")
    vs = vercel_stats()
    rows = [("REPOSITORIES", count),
            ("COMMITS", vs.get("commits", "-")),
            ("PULL REQUESTS", vs.get("prs", "-")),
            ("STARS EARNED", vs.get("stars", sum(r["stargazerCount"] for r in repos))),
            ("FOLLOWERS", user["followers"]["totalCount"]),
            ("PRIMARY STACK", top[0] if top else "-")]
    b = [rule(36, 26, 964, 4), rule(36, 34, 964),
         text(36, 60, "@" + LOGIN.upper()),
         text(500, 60, "OPEN-SOURCE PROFILE", fill=FG, anchor="middle", extra='font-weight="bold" letter-spacing="3"'),
         text(964, 60, f"EDITION {datetime.date.today().year}", anchor="end"),
         rule(36, 76, 964),
         f'<rect x="36" y="100" width="9" height="9" fill="{FG}"/>',
         text(54, 110, "GITHUB PROFILE", fill=FG, extra='font-weight="bold" letter-spacing="2"'),
         text(36, 188, LOGIN + ".", 66, FG, font=SERIF, extra='font-weight="bold"'),
         text(36, 228, "Software engineering student.", 19, "#c4c4c4", font=SERIF, extra='font-style="italic"'),
         rule(36, 302, 570),
         text(36, 332, ("LANGUAGES: " + ", ".join(top[:4])) if top else "LANGUAGES: -"),
         f'<rect x="456" y="92" width="128" height="148" fill="none" stroke="{LINE}"/>',
         portrait(user["avatarUrl"], 460, 96, 120),
         text(520, 233, "FIG. 1", 11, anchor="middle"),
         f'<path d="M612 94V344" stroke="{LINE}"/>']
    for i, (k, v) in enumerate(rows):
        y = 122 + i * 42
        b += [text(644, y, k, 12), text(964, y + 1, v, 17, FG, "end", SERIF, 'font-weight="bold"'), rule(644, y + 15, 964)]
    b.append(rule(36, 362, 964))
    return wrap(386, "".join(b))

def wrap(h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {h}" width="1000" height="{h}">'
            f'<rect x="1" y="1" width="998" height="{h-2}" rx="14" fill="{BG}" stroke="{LINE}"/>{body}</svg>')

def shooter(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    shade = {"NONE": "#1f1f1f", "FIRST_QUARTILE": "#4a4a4a", "SECOND_QUARTILE": "#777777",
             "THIRD_QUARTILE": "#b0b0b0", "FOURTH_QUARTILE": "#f5f5f5"}
    cells, targets = [], []
    for w, week in enumerate(cal["weeks"][-53:]):
        for d in week["contributionDays"]:
            x, y = 62 + w * 17, 70 + d["weekday"] * 17
            cells.append(f'<rect x="{x}" y="{y}" width="13" height="13" fill="#1f1f1f"/>')
            if d["contributionCount"]:
                targets.append((x, y, shade[d["contributionLevel"]]))
    targets = targets[-60:]
    step = 0.6
    total = max(len(targets), 1) * step + 2
    k = lambda t: f"{t/total:.5f}"
    shots, path, times = [], [], []
    for i, (x, y, color) in enumerate(targets):
        cx, aim, fire, hit = x + 6.5, i * step + .3, i * step + .35, i * step + .55
        path.append(f"{cx} 0"); times.append(k(aim))
        path.append(f"{cx} 0"); times.append(k(fire))
        shots.append(
            f'<rect x="{x}" y="{y}" width="13" height="13" fill="{color}"><animate attributeName="opacity" dur="{total}s" repeatCount="indefinite" calcMode="discrete" values="1;0" keyTimes="0;{k(hit)}"/></rect>'
            f'<rect x="{cx-1.5}" y="220" width="3" height="14" fill="#fff" opacity="0">'
            f'<animate attributeName="y" dur="{total}s" repeatCount="indefinite" values="220;220;{y};{y}" keyTimes="0;{k(fire)};{k(hit)};1"/>'
            f'<animate attributeName="opacity" dur="{total}s" repeatCount="indefinite" calcMode="discrete" values="0;1;0" keyTimes="0;{k(fire)};{k(hit)}"/></rect>'
            f'<circle cx="{cx}" cy="{y+6.5}" r="0" fill="none" stroke="#fff" stroke-width="2" opacity="0">'
            f'<animate attributeName="r" dur="{total}s" repeatCount="indefinite" values="0;0;16;16" keyTimes="0;{k(hit)};{k(hit+.3)};1"/>'
            f'<animate attributeName="opacity" dur="{total}s" repeatCount="indefinite" calcMode="discrete" values="0;1;0" keyTimes="0;{k(hit)};{k(hit+.3)}"/></circle>')
    move = ""
    if path:
        move = (f'<animateTransform attributeName="transform" type="translate" dur="{total}s" repeatCount="indefinite" '
                f'values="{";".join([path[0]] + path + [path[-1]])}" keyTimes="{";".join(["0"] + times + ["1"])}"/>')
    ship = (f'<g transform="translate(500 0)">{move}<path d="M0 222L-22 258L0 250L22 258Z" fill="{BG}" stroke="#fff" stroke-width="2"/>'
            f'<circle cy="240" r="3" fill="#fff"/></g>')
    b = [f'<rect x="26" y="24" width="9" height="9" fill="{FG}"/>',
         text(44, 33, "SPACE SHOOTER", fill=FG, extra='font-weight="bold" letter-spacing="2"'),
         text(974, 33, f"@{LOGIN} · LIVE SVG", anchor="end"), rule(26, 48, 974),
         text(52, 98, "MON", 10, anchor="end"), text(52, 132, "WED", 10, anchor="end"), text(52, 166, "FRI", 10, anchor="end"),
         "".join(cells), "".join(shots), ship, rule(26, 272, 974),
         text(26, 296, f'{cal["totalContributions"]} CONTRIBUTIONS IN THE LAST YEAR'),
         text(974, 296, f"{len(targets)} TARGETS", fill=FG, anchor="end")]
    return wrap(316, "".join(b))

if __name__ == "__main__":
    user, repos = fetch()
    for name, svg in (("profile", profile(user, repos)), ("shooter", shooter(user))):
        with open(f"assets/{name}.svg", "w", encoding="utf-8") as f:
            f.write(svg)

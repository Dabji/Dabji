"""Actualiza el perfil: tarjetas SVG, actividad reciente y proyectos (ES + EN).

Todo sale de la API de GitHub y se guarda en el repositorio, así el README no
depende de servicios externos para las tarjetas. Solo usa la biblioteca estándar.

Uso local:  GITHUB_TOKEN=$(gh auth token) python .github/scripts/update_profile.py
"""
import json
import os
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = "Dabji"
TOKEN = os.environ["GITHUB_TOKEN"]
RAIZ = Path(__file__).resolve().parents[2]
TARJETAS = RAIZ / "assets" / "cards"
BOGOTA = timezone(timedelta(hours=-5))
LANGS = ("es", "en")

NEXUS_WEB = "Nexus-Battle-Web"  # encabeza la lista de su grupo
TABLERO = "Nexus-Battle-Management"  # no es una app: es el tablero del equipo, al estilo Jira
DEMOS_FIJAS = {"Simulador-Credito-UPB"}  # se enlazan aunque no respondan desde fuera de la UPB
UPB = ["Simulador-Credito-UPB", "Turismo-Cali-UPB", "Hegemony-Linear",
       "Veterinaria", "RailLink", "PixelPets-UPB"]
MAX_ACTIVIDAD = 8
MAX_ESTRELLAS = 2

FONDO, AZUL, MORADO, TEXTO, GRIS, DORADO = (
    "#0d1117", "#7aa2f7", "#bb9af7", "#c0caf5", "#8b93b8", "#e0af68")
FUENTE = "'Segoe UI', Ubuntu, 'Helvetica Neue', Sans-Serif"

MESES = {
    "es": "ene feb mar abr may jun jul ago sep oct nov dic".split(),
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
}

T = {
    "es": {
        "push": "Subió cambios a {repo}", "merge": "Integró {prs} en {repo}",
        "openpr": "Abrió {prs} en {repo}", "openissue": "Abrió {prs} en {repo}",
        "closeissue": "Cerró {prs} en {repo}", "repo": "Creó el repositorio {repo}",
        "release": "Publicó {prs} en {repo}", "star": "Le dio una estrella a {repo}",
        "fork": "Hizo fork de {repo}", "public": "Hizo público {repo}",
        "header": "| | 🔥 Últimos movimientos | |", "empty": "_Sin actividad pública reciente_",
        "sub": "Se actualiza cada 3 días", "mas": "y {n} más",
        "stats": "Estadísticas de GitHub", "stars": "Estrellas recibidas", "commits": "Commits",
        "prs": "Pull requests", "issues": "Issues", "repos": "Proyectos públicos",
        "langs": "Lenguajes más usados", "racha": "Racha de contribuciones",
        "total": "Contribuciones", "actual": "Racha actual", "mejor": "Mejor racha",
        "dias": "días", "dia": "día", "desde": "desde {f}",
        "grafico": "Contribuciones por semana en el último año",
        "cols": "| Proyecto | Qué hace | Lenguajes | ⭐ |", "demo": "Ver demo",
        "nexus": "Nexus Battles VI", "nexus_n": "{n} repositorios de código y el tablero de gestión",
        "apros": "APROS", "apros_n": "Las dos partes de la prueba técnica con la que entré a APROS.",
        "upb": "Proyectos UPB", "otros": "Otros proyectos",
    },
    "en": {
        "push": "Pushed changes to {repo}", "merge": "Merged {prs} in {repo}",
        "openpr": "Opened {prs} in {repo}", "openissue": "Opened {prs} in {repo}",
        "closeissue": "Closed {prs} in {repo}", "repo": "Created repository {repo}",
        "release": "Released {prs} in {repo}", "star": "Starred {repo}",
        "fork": "Forked {repo}", "public": "Made {repo} public",
        "header": "| | 🔥 Latest moves | |", "empty": "_No recent public activity_",
        "sub": "Updated every 3 days", "mas": "and {n} more",
        "stats": "GitHub stats", "stars": "Stars earned", "commits": "Commits",
        "prs": "Pull requests", "issues": "Issues", "repos": "Public projects",
        "langs": "Most used languages", "racha": "Contribution streak",
        "total": "Contributions", "actual": "Current streak", "mejor": "Longest streak",
        "dias": "days", "dia": "day", "desde": "since {f}",
        "grafico": "Weekly contributions over the last year",
        "cols": "| Project | What it does | Languages | ⭐ |", "demo": "Live demo",
        "nexus": "Nexus Battles VI", "nexus_n": "{n} code repositories and the management board",
        "apros": "APROS", "apros_n": "Both halves of the technical test that got me into APROS.",
        "upb": "UPB projects", "otros": "Other projects",
    },
}

# Reemplaza la descripción de GitHub solo en el README en español
ES = {
    TABLERO: "📋 Management: el tablero del equipo al estilo Jira, llevado en GitHub. No es una app: reúne el backlog, las historias de usuario, los sprints y las métricas de 3 equipos, con 586 issues (UPB)",
}

# Las descripciones de GitHub están en español; si falta una aquí, se usa esa.
EN = {
    "Nexus-Battle-Web": "🎮 Nexus Battles VI: web RPG with turn-based battles, missions, auctions and tournaments. React + TypeScript, 15 repositories (UPB)",
    "Nexus-Battle-Combat": "⚔️ Combat: turn-based battle engine with verifiable randomness, live chat and AI (MCTS + ONNX). NestJS + MongoDB (UPB)",
    "Nexus-Battle-Tournament": "🏆 Tournament: double-elimination tournaments with sign-up, brackets, streaming and prizes. NestJS + PostgreSQL (UPB)",
    "Nexus-Battle-Infrastructure": "☁️ Infrastructure: AWS with Terraform, service contracts and 25 architecture decisions (UPB)",
    TABLERO: "📋 Management: the team's Jira-style board, run on GitHub. Not an app: it holds the backlog, user stories, sprints and metrics for 3 teams, with 586 issues (UPB)",
    "Nexus-Battle-Auction": "🔨 Auction: live auctions, automatic bidding and buy-it-now. NestJS + PostgreSQL + WebSocket (UPB)",
    "Nexus-Battle-Account": "🔐 Account: sign-up, two-factor sessions, roles, sanctions and privacy. NestJS + PostgreSQL + Cognito (UPB)",
    "Nexus-Battle-Missions": "🗺️ Missions: timed missions, difficulty levels, bosses and battle reports. NestJS + PostgreSQL (UPB)",
    "Nexus-Battle-Player-Inventory": "🎒 Player-Inventory: heroes, equipment, experience and chests. NestJS + MongoDB (UPB)",
    "Nexus-Battle-Catalog": "📚 Catalog: products, heroes, skills and their administration. NestJS + MongoDB + SQS outbox (UPB)",
    "Nexus-Battle-Wallet": "💰 Wallet: credit balance, holds, bets and transaction ledger. NestJS + PostgreSQL (UPB)",
    "Nexus-Battle-Commerce": "🛒 Commerce: cart, orders and simulated payment with saga-based delivery. NestJS + PostgreSQL (UPB)",
    "Nexus-Battle-Community": "💬 Community: comments, reviews, reports and moderation. NestJS + PostgreSQL (UPB)",
    "Nexus-Battle-Notifications": "🔔 Notifications: in-app alerts, emails and announcements with idempotent delivery. Node.js + TypeScript 7 + SQS (UPB)",
    "Nexus-Battle-Chatbot": "🤖 Chatbot: custom Python assistant without an LLM (TF-IDF + logistic regression). FastAPI + scikit-learn (UPB)",
    "apros-react-todo": "✅ APROS To-Do: task list with live progress, saved in the browser. React 19 + Vite + Playwright",
    "apros-landing-theme": "🌐 APROS Landing: custom WordPress theme with service filtering and sorting, no page builders or frameworks. PHP + JavaScript + Playwright",
    "PixelPets-UPB": "🐾 PixelPets: digital showcase of collectible pets with search, species and rarity filters, and price sorting. React + Vite + Tailwind (UPB)",
    "Turismo-Cali-UPB": "🌊 Ruta 7 Ríos: academic tourism management system for Santiago de Cali, with a public landing page, Node.js/Prisma backend and WAN infrastructure evidence.",
    "Simulador-Credito-UPB": "💰 Educational credit simulator for Universidad Pontificia Bolivariana (UPB). Built with React, Node.js, Clean Architecture and a RESTful API.",
    "Hegemony-Linear": "🎲 Hegemony Linear: hotseat political economy web simulator for Numerical Analysis (UPB), built with React, FastAPI and Newton-Raphson.",
    "Veterinaria": "🐾 Veterinaria SOS: clinic management system (POS, inventory, medical records). Software Engineering MVP (UPB) built with JavaFX, plain JDBC and PostgreSQL.",
    "RailLink": "🚂 RailLink: train management system (MVC). Data Structures project (UPB) with collections and graphs built from scratch, without java.util.",
}


# ---------------------------------------------------------------- API

def pedir(url, cuerpo=None):
    req = urllib.request.Request(
        url, data=json.dumps(cuerpo).encode() if cuerpo else None,
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def api(ruta):
    return pedir(f"https://api.github.com{ruta}")


def graphql(consulta):
    r = pedir("https://api.github.com/graphql", {"query": consulta})
    if r.get("errors"):
        raise RuntimeError(r["errors"])
    return r["data"]["user"]


def responde(url):
    """True si la demo abre; así no se enlazan sitios caídos."""
    if not url.startswith("http"):
        return False
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status == 200
        except (OSError, ValueError):
            continue
    return False


def cargar():
    u = graphql(f'''{{user(login:"{USER}"){{
      pullRequests{{totalCount}} issues{{totalCount}} followers{{totalCount}}
      contributionsCollection{{contributionYears}}
      repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){{nodes{{
        name description homepageUrl url stargazerCount forkCount pushedAt
        primaryLanguage{{name color}}
        repositoryTopics(first:30){{nodes{{topic{{name}}}}}}
        languages(first:20,orderBy:{{field:SIZE,direction:DESC}}){{edges{{size node{{name color}}}}}}
      }}}}}}}}''')
    anios = u["contributionsCollection"]["contributionYears"]
    partes = "".join(
        f'''a{a}:contributionsCollection(from:"{a}-01-01T00:00:00Z",to:"{a}-12-31T23:59:59Z"){{
          totalCommitContributions totalPullRequestReviewContributions
          contributionCalendar{{weeks{{contributionDays{{date contributionCount}}}}}}}} '''
        for a in anios)
    c = graphql(f'{{user(login:"{USER}"){{{partes}}}}}')
    dias = {}
    for col in c.values():
        for s in col["contributionCalendar"]["weeks"]:
            for d in s["contributionDays"]:
                dias[date.fromisoformat(d["date"])] = d["contributionCount"]
    repos = [r for r in u["repositories"]["nodes"] if r["name"].lower() != USER.lower()]
    for r in repos:
        r["topics"] = {n["topic"]["name"] for n in r["repositoryTopics"]["nodes"]}
        r["homepageUrl"] = r["homepageUrl"] or ""
    with ThreadPoolExecutor(8) as ex:
        abiertas = list(ex.map(lambda r: responde(r["homepageUrl"]), repos))
    for r, abre in zip(repos, abiertas):
        r["demo"] = r["homepageUrl"] if abre or r["name"] in DEMOS_FIJAS else ""
    # Por estrellas; si empatan, por copias (forks) y luego el más reciente
    repos.sort(key=lambda r: (r["stargazerCount"], r["forkCount"], r["pushedAt"]), reverse=True)
    return {
        "repos": repos, "dias": dias,
        "commits": sum(x["totalCommitContributions"] for x in c.values()),
        "prs": u["pullRequests"]["totalCount"], "issues": u["issues"]["totalCount"],
        "revisiones": sum(x["totalPullRequestReviewContributions"] for x in c.values()),
        "seguidores": u["followers"]["totalCount"],
    }


# ---------------------------------------------------------------- Utilidades

def fecha(d, lang, anio=True):
    m = MESES[lang][d.month - 1]
    corta = f"{d.day} {m}" if lang == "es" else f"{m} {d.day}"
    if not anio:
        return corta
    return f"{corta} {d.year}" if lang == "es" else f"{corta}, {d.year}"


def num(n, lang):
    s = f"{n:,}"
    return s.replace(",", ".") if lang == "es" else s


def descripcion(r, lang):
    base = r["description"] or r["name"]
    return (EN if lang == "en" else ES).get(r["name"], base)


def lenguajes(r):
    """Hasta 3 lenguajes con al menos el 10 % del código."""
    if r["name"] == TABLERO:
        return "GitHub Issues"
    ed = r["languages"]["edges"]
    total = sum(e["size"] for e in ed)
    return ", ".join(e["node"]["name"] for e in ed[:3] if e["size"] >= total / 10) or "—"


def partir(texto, ancho, lineas):
    out, actual = [], ""
    for p in texto.split():
        if len(actual) + len(p) + 1 > ancho and actual:
            out.append(actual)
            actual = p
        else:
            actual = f"{actual} {p}".strip()
    out.append(actual)
    if len(out) > lineas:
        out = out[:lineas]
        out[-1] = out[-1][:ancho - 1].rstrip(" ,.;:") + "…"
    return out


# ---------------------------------------------------------------- Tarjetas SVG

def svg(w, h, titulo, cuerpo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(titulo, {chr(34): "&quot;"})}">'
            f'<title>{escape(titulo)}</title>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="8" fill="{FONDO}" stroke="#30363d"/>'
            f'<g font-family="{FUENTE}">{cuerpo}</g></svg>\n')


def txt(x, y, s, color=TEXTO, tam=14, peso=400, ancla="start"):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{tam}" font-weight="{peso}" '
            f'text-anchor="{ancla}">{escape(str(s))}</text>')


def nota(d, estrellas):
    """Misma fórmula de github-readme-stats (calculateRank.js): nota y percentil."""
    def exp(x):
        return 1 - 2 ** -x

    def log(x):
        return x / (1 + x)

    p = 100 * (1 - (2 * exp(d["commits"] / 1000) + 3 * exp(d["prs"] / 50)
                    + exp(d["issues"] / 25) + exp(d["revisiones"] / 2)
                    + 4 * log(estrellas / 50) + log(d["seguidores"] / 10)) / 12)
    niveles = zip((1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100),
                  ("S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"))
    return next(n for tope, n in niveles if p <= tope), p


def tarjeta_stats(d, lang):
    t = T[lang]
    estrellas = sum(r["stargazerCount"] for r in d["repos"])
    filas = [("★", t["stars"], estrellas),
             ("●", t["commits"], d["commits"]), ("⇄", t["prs"], d["prs"]),
             ("!", t["issues"], d["issues"]), ("▣", t["repos"], len(d["repos"]))]
    c = txt(25, 36, t["stats"], AZUL, 18, 600)
    for i, (ico, nombre, v) in enumerate(filas):
        y = 68 + i * 26
        c += (txt(33, y, ico, DORADO, 15, 700, "middle") + txt(52, y, nombre)
              + txt(258, y, num(v, lang), MORADO, 15, 700, "end"))
    nivel, p = nota(d, estrellas)
    largo = 2 * 3.14159 * 42
    c += (f'<g fill="none" stroke-width="7"><circle cx="340" cy="112" r="42" stroke="{AZUL}" stroke-opacity=".2"/>'
          f'<circle cx="340" cy="112" r="42" stroke="{AZUL}" stroke-linecap="round" transform="rotate(-90 340 112)" '
          f'stroke-dasharray="{largo * (100 - p) / 100:.1f} {largo:.1f}"/></g>'
          + txt(340, 122, nivel, TEXTO, 28, 700, "middle"))
    return svg(420, 195, t["stats"], c)


def tarjeta_langs(d, lang):
    t, suma, color = T[lang], {}, {}
    for r in d["repos"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            suma[n] = suma.get(n, 0) + e["size"]
            color[n] = e["node"]["color"] or GRIS
    total = sum(suma.values())
    top = sorted(suma.items(), key=lambda x: -x[1])[:8]
    c = txt(25, 36, t["langs"], AZUL, 18, 600)
    c += '<clipPath id="b"><rect x="25" y="54" width="370" height="10" rx="5"/></clipPath><g clip-path="url(#b)">'
    x = 25.0
    for n, v in top:
        w = max(370 * v / total, 2)
        c += f'<rect x="{x:.1f}" y="54" width="{w + 0.5:.1f}" height="10" fill="{color[n]}"/>'
        x += w
    c += "</g>"
    for i, (n, v) in enumerate(top):
        cx, y = 25 + (i % 2) * 190, 92 + (i // 2) * 25
        pct = f"{100 * v / total:.1f}%"
        if lang == "es":
            pct = pct.replace(".", ",")
        c += (f'<circle cx="{cx + 5}" cy="{y - 5}" r="5" fill="{color[n]}"/>'
              + txt(cx + 18, y, n, TEXTO, 13) + txt(cx + 180, y, pct, GRIS, 13, 400, "end"))
    return svg(420, 195, t["langs"], c)


def rachas(dias, hoy):
    orden = sorted(x for x in dias if x <= hoy)
    mejor, corrida = (0, None, None), 0
    for x in orden:
        corrida = corrida + 1 if dias[x] else 0
        if corrida > mejor[0]:
            mejor = (corrida, x - timedelta(days=corrida - 1), x)
    # Un día en curso sin contribuciones todavía no corta la racha
    fin = hoy if dias.get(hoy) else hoy - timedelta(days=1)
    n = 0
    while dias.get(fin - timedelta(days=n)):
        n += 1
    return mejor, (n, fin - timedelta(days=max(n - 1, 0)), fin)


def tarjeta_racha(d, lang, hoy):
    t = T[lang]
    mejor, actual = rachas(d["dias"], hoy)
    activos = [x for x, n in d["dias"].items() if n]
    total = sum(n for x, n in d["dias"].items() if x <= hoy)

    def rango(r):
        if not r[0]:
            return "—"
        a, b = fecha(r[1], lang, False), fecha(r[2], lang, r[2].year != hoy.year)
        return b if r[0] == 1 else f"{a} – {b}"

    def dias(n):
        return f"{n} {t['dia'] if n == 1 else t['dias']}"

    cols = [(num(total, lang), t["total"], t["desde"].format(f=fecha(min(activos), lang)), AZUL),
            (dias(actual[0]), t["actual"], rango(actual), DORADO),
            (dias(mejor[0]), t["mejor"], rango(mejor), MORADO)]
    c = ""
    for i, (v, nombre, pie, col) in enumerate(cols):
        x = 143 + i * 287
        c += (txt(x, 56, v, col, 28, 700, "middle") + txt(x, 84, nombre, TEXTO, 14, 600, "middle")
              + txt(x, 106, pie, GRIS, 12, 400, "middle"))
        if i:
            c += f'<path d="M{x - 143} 28V108" stroke="#2a3150"/>'
    return svg(860, 132, t["racha"], c)


def tarjeta_grafico(d, lang, hoy):
    t = T[lang]
    # 53 semanas; cada punto suma los 7 días que terminan en esa fecha
    serie = [hoy - timedelta(days=7 * (52 - i)) for i in range(53)]
    vals = [sum(d["dias"].get(x - timedelta(days=k), 0) for k in range(7)) for x in serie]
    paso = next(p for p in (1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 5000) if p * 4 >= max(vals))
    x0, x1, y0, y1 = 55, 835, 215, 60
    pts = [(x0 + (x1 - x0) * i / 52, y0 - (y0 - y1) * v / (paso * 4)) for i, v in enumerate(vals)]
    c = txt(430, 34, t["grafico"], AZUL, 18, 600, "middle")
    for i in range(5):
        y = y0 - (y0 - y1) * i / 4
        c += (f'<path d="M{x0} {y:.1f}H{x1}" stroke="#1f2540"/>'
              + txt(x0 - 10, round(y + 4, 1), paso * i, GRIS, 11, 400, "end"))
    linea = " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    c += (f'<path d="M{x0} {y0} L{linea} L{x1} {y0}Z" fill="{MORADO}" fill-opacity=".18"/>'
          f'<path d="M{linea}" fill="none" stroke="{MORADO}" stroke-width="2.5" stroke-linejoin="round"/>')
    c += "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{TEXTO}"/>' for x, y in pts)
    for i in range(1, 53):
        if serie[i].month != serie[i - 1].month:
            c += txt(round(pts[i][0], 1), 238, MESES[lang][serie[i].month - 1], GRIS, 11, 400, "middle")
    return svg(860, 255, t["grafico"], c)


def tarjeta_pin(r, lang):
    c = txt(20, 32, r["name"], AZUL, 16, 600)
    for i, l in enumerate(partir(descripcion(r, lang), 62, 3)):
        c += txt(20, 56 + i * 19, l, TEXTO, 13)
    x, pl = 20, r["primaryLanguage"]
    if pl:
        c += (f'<circle cx="26" cy="123" r="6" fill="{pl["color"] or GRIS}"/>'
              + txt(38, 128, pl["name"], GRIS, 13))
        x = 60 + len(pl["name"]) * 8
    c += txt(x, 128, f"★ {r['stargazerCount']}", DORADO, 13)
    # Icono de fork dibujado: el símbolo no existe en todas las fuentes
    c += (f'<g transform="translate({x + 48} 117)" fill="none" stroke="{MORADO}" stroke-width="1.4">'
          '<circle cx="2.5" cy="2.5" r="1.8"/><circle cx="9.5" cy="2.5" r="1.8"/><circle cx="6" cy="10.5" r="1.8"/>'
          '<path d="M2.5 4.3V5.5Q2.5 6.5 3.5 6.5H8.5Q9.5 6.5 9.5 5.5V4.3M6 6.5V8.7"/></g>'
          + txt(x + 65, 128, r["forkCount"], MORADO, 13))
    return svg(420, 145, r["name"], c)


# ---------------------------------------------------------------- Secciones

def actividad(eventos, lang):
    t, grupos = T[lang], {}
    for e in eventos:
        repo, p, ty = e["repo"]["name"], e["payload"], e["type"]
        url, k, ref = f"https://github.com/{repo}", None, None
        if ty == "PushEvent":
            k = ("⚡", "push")
        elif ty == "PullRequestEvent":
            # La API manda "merged" como acción; antes era "closed" + merged=true
            if p["action"] == "merged" or p.get("pull_request", {}).get("merged"):
                k = ("🎉", "merge")
            elif p["action"] == "opened":
                k = ("🔀", "openpr")
            n = p.get("number") or p["pull_request"]["number"]
            ref = f"[#{n}]({url}/pull/{n})"
        elif ty == "IssuesEvent" and p["action"] in ("opened", "closed"):
            k = ("🐛", "openissue") if p["action"] == "opened" else ("✅", "closeissue")
            n = p["issue"]["number"]
            ref = f"[#{n}]({url}/issues/{n})"
        elif ty == "CreateEvent" and p.get("ref_type") == "repository":
            k = ("🚀", "repo")
        elif ty == "ReleaseEvent" and p["action"] == "published":
            k, tag = ("📦", "release"), p["release"]["tag_name"]
            ref = f"[{tag}]({url}/releases/tag/{tag})"
        elif ty == "WatchEvent" and not repo.startswith(f"{USER}/"):
            k = ("⭐", "star")
        elif ty == "ForkEvent":
            k = ("🍴", "fork")
        elif ty == "PublicEvent":
            k = ("🌍", "public")
        if not k or repo == f"{USER}/{USER}":
            continue
        g = grupos.setdefault((k, repo), {"refs": [], "cuando": e["created_at"]})
        if ref and ref not in g["refs"]:
            g["refs"].append(ref)
    # Un PR ya integrado no se repite como abierto
    for (k, repo), g in list(grupos.items()):
        if k[1] == "openpr":
            hechos = grupos.get((("🎉", "merge"), repo), {"refs": []})["refs"]
            g["refs"] = [x for x in g["refs"] if x not in hechos]
            if not g["refs"]:
                del grupos[(k, repo)]
    filas, estrellas = [], 0
    for ((emoji, clave), repo), g in grupos.items():
        if clave == "star":
            estrellas += 1
            if estrellas > MAX_ESTRELLAS:
                continue
        refs = ", ".join(g["refs"][:3])
        if len(g["refs"]) > 3:
            refs += " " + t["mas"].format(n=len(g["refs"]) - 3)
        dia = datetime.fromisoformat(g["cuando"].replace("Z", "+00:00")).astimezone(BOGOTA)
        texto = t[clave].format(prs=refs, repo=f"[`{repo}`](https://github.com/{repo})")
        filas.append(f"| {emoji} | {texto} | 🕓 *{fecha(dia, lang)}* |")
        if len(filas) == MAX_ACTIVIDAD:
            break
    if not filas:
        return t["empty"]
    return "\n".join(['<div align="center">', "", t["header"],
                      "|:---:|:----------------------|:---:|", *filas, "", "</div>"])


def destacados(repos):
    return [r for r in repos if r["name"] != TABLERO][:6]  # ya vienen ordenados en cargar()


def seccion_destacados(repos, lang):
    # Sin tabla: GitHub sombrea las filas pares y se veía un marco tras las tarjetas
    pins = [f'<a href="{r["url"]}"><img src="assets/cards/pin-{r["name"]}-{lang}.svg" '
            f'alt="{r["name"]}" width="48%" /></a>' for r in destacados(repos)]
    filas = ["&nbsp;".join(pins[i:i + 2]) for i in range(0, len(pins), 2)]
    return "\n".join(['<div align="center">', "", f"<sub>🔄 {T[lang]['sub']}</sub>", "",
                      "\n\n".join(filas), "", "</div>"])


def seccion_todos(repos, lang):
    t = T[lang]

    def tabla(lista):
        filas = [t["cols"], "|:--|:--|:--|:--:|"]
        for r in lista:
            demo = f'<br/>[🌐 {t["demo"]}]({r["demo"]})' if r["demo"] else ""
            leng = lenguajes(r)
            desc = descripcion(r, lang).replace("|", "\\|")
            filas.append(f"| [**{r['name']}**]({r['url']}){demo} | {desc} | {leng} | {r['stargazerCount']} |")
        return "\n".join(filas)

    nexus = [r for r in repos if "nexus-battles" in r["topics"]]
    nexus.sort(key=lambda r: (r["name"] == TABLERO, r["name"] != NEXUS_WEB, r["name"]))
    apros = [r for r in repos if r["name"].startswith("apros-")]
    upb = sorted((r for r in repos if r["name"] in UPB), key=lambda r: UPB.index(r["name"]))
    vistos = {r["name"] for r in nexus + apros + upb}
    otros = [r for r in repos if r["name"] not in vistos]

    out = [f"### 🎓 {t['upb']}", "", tabla(upb), "",
           f"### 🌐 {t['apros']}", "", t["apros_n"], "", tabla(apros), "",
           f"### ⚔️ {t['nexus']}", "", "<details>",
           f"<summary><b>{t['nexus_n'].format(n=len([r for r in nexus if r["name"] != TABLERO]))}</b></summary>", "",
           tabla(nexus), "", "</details>"]
    if otros:
        out += ["", f"### 📦 {t['otros']}", "", tabla(otros)]
    return "\n".join(out)


def inyectar(md, marca, contenido):
    ini, fin = f"<!--START_SECTION:{marca}-->", f"<!--END_SECTION:{marca}-->"
    if md.count(ini) != 1 or md.count(fin) != 1:
        raise RuntimeError(f"Faltan o se repiten los marcadores de {marca}")
    return re.sub(re.escape(ini) + ".*?" + re.escape(fin),
                  lambda _: f"{ini}\n{contenido}\n{fin}", md, flags=re.S)


def main():
    datos = cargar()
    eventos = api(f"/users/{USER}/events/public?per_page=100")
    hoy = datetime.now(BOGOTA).date()

    # Primero se genera todo; si algo falla, los archivos anteriores quedan intactos
    salida = {}
    for lang in LANGS:
        salida[TARJETAS / f"stats-{lang}.svg"] = tarjeta_stats(datos, lang)
        salida[TARJETAS / f"langs-{lang}.svg"] = tarjeta_langs(datos, lang)
        salida[TARJETAS / f"streak-{lang}.svg"] = tarjeta_racha(datos, lang, hoy)
        salida[TARJETAS / f"activity-{lang}.svg"] = tarjeta_grafico(datos, lang, hoy)
        for r in destacados(datos["repos"]):
            salida[TARJETAS / f"pin-{r['name']}-{lang}.svg"] = tarjeta_pin(r, lang)
        archivo = RAIZ / ("README.md" if lang == "es" else "README.en.md")
        md = archivo.read_text(encoding="utf-8")
        md = inyectar(md, "activity", actividad(eventos, lang))
        md = inyectar(md, "projects", seccion_destacados(datos["repos"], lang))
        md = inyectar(md, "all-projects", seccion_todos(datos["repos"], lang))
        salida[archivo] = md

    TARJETAS.mkdir(parents=True, exist_ok=True)
    for viejo in TARJETAS.glob("pin-*.svg"):
        if viejo not in salida:
            viejo.unlink()
    for ruta, contenido in salida.items():
        ruta.write_text(contenido, encoding="utf-8", newline="\n")
    print(f"{len(datos['repos'])} proyectos, {len(salida)} archivos actualizados")


if __name__ == "__main__":
    main()

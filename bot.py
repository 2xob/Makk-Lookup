import discord
from discord.ext import commands
from discord import app_commands
import aiohttp
import asyncio
import os
import io
import re
import logging
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("bot")

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
BRIX_API_KEY  = os.environ["BRIX_API_KEY"]
BRIX_API_URL  = os.getenv("BRIX_API_URL", "https://brixhub.net/api/v1")

ADMIN_IDS = {
    int(os.getenv("ADMIN_ID_1", "000000000000000001")),
    int(os.getenv("ADMIN_ID_2", "000000000000000002")),
}

blocked_users: set[int] = set()
hidden_names:  set[tuple[str, str]] = set()

GOLD   = discord.Color.from_rgb(255, 210, 0)
PURPLE = discord.Color.from_rgb(160, 80, 255)
WHITE  = discord.Color.from_rgb(180, 180, 180)
RED    = discord.Color.from_rgb(200, 40, 40)
GREEN  = discord.Color.from_rgb(30, 200, 100)
BLUE   = discord.Color.from_rgb(80, 160, 255)

BANNER = (
    "https://media.discordapp.net/attachments/1400771186580783185"
    "/1507780499593101372/MAKK.png?ex=6a132584&is=6a11d404"
    "&hm=d81c5f31c42a1701117a8d4cda3e5251f4bcc9ac2e30debea9d37b249f610587"
    "&=&format=webp&quality=lossless&width=1232&height=693"
)

FOOTER_CREDIT = "-- MAKK LOOKUP / @2xob - @pakitorplt / --"

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ─── Champs d'affichage ───────────────────────────────────────────────────────

DISPLAY = [
    ("date_naissance",    "🎂 Naissance"),
    ("genre",             "⚧ Genre"),
    ("civilite",          "🪪 Civilité"),
    ("nom_naissance",     "📛 Nom nais."),
    ("nom_affichage",     "🏷 Affichage"),
    ("nom_utilisateur",   "👤 Login"),
    ("discord_id",        "🎮 Discord ID"),
    ("adresse",           "🏠 Adresse"),
    ("complement_adresse","↳ Complément"),
    ("code_postal",       "↳ CP"),
    ("ville",             "🏙 Ville"),
    ("departement",       "↳ Dép."),
    ("region",            "🗺 Région"),
    ("pays",              "🌍 Pays"),
    ("ville_naissance",   "📍 Ville nais."),
    ("lieu_naissance",    "↳ Lieu nais."),
    ("email",             "📧 Email"),
    ("telephone",         "📞 Téléphone"),
    ("mobile",            "📱 Mobile"),
    ("adresse_ip",        "🌐 IP"),
    ("nir",               "🔑 NIR"),
    ("iban",              "🏦 IBAN"),
    ("bic",               "↳ BIC"),
    ("siret",             "🏢 SIRET"),
    ("siren",             "↳ SIREN"),
    ("immatriculation",   "🚗 Immat."),
    ("vin_plaque",        "↳ VIN/Plaque"),
    ("marque",            "↳ Marque"),
    ("modele",            "↳ Modèle"),
    ("societe",           "💼 Société"),
    ("profession",        "↳ Profession"),
    ("fonction",          "↳ Fonction"),
]

TXT_FIELDS = [
    ("nom_famille","Nom"), ("prenom","Prénom"), ("nom_naissance","Nom naissance"),
    ("nom_affichage","Affichage"), ("nom_utilisateur","Login"), ("discord_id","Discord ID"),
    ("date_naissance","Naissance"), ("genre","Genre"), ("civilite","Civilité"),
    ("email","Email"), ("telephone","Téléphone"), ("mobile","Mobile"), ("adresse_ip","IP"),
    ("adresse","Adresse"), ("complement_adresse","Complément"),
    ("code_postal","CP"), ("ville","Ville"), ("pays","Pays"),
    ("region","Région"), ("departement","Dép."),
    ("ville_naissance","Ville nais."), ("lieu_naissance","Lieu nais."),
    ("nir","NIR"), ("iban","IBAN"), ("bic","BIC"),
    ("siret","SIRET"), ("siren","SIREN"),
    ("immatriculation","Immat."), ("marque","Marque"), ("modele","Modèle"), ("vin_plaque","VIN/Plaque"),
    ("societe","Société"), ("profession","Profession"), ("fonction","Fonction"),
]


# ─── Guards ───────────────────────────────────────────────────────────────────

def is_admin(uid: int) -> bool:   return uid in ADMIN_IDS
def is_blocked(uid: int) -> bool: return uid in blocked_users
def is_hidden(prenom: str, nom: str) -> bool:
    return (prenom.strip().lower(), nom.strip().lower()) in hidden_names


# ─── Détection d'un ID Discord ────────────────────────────────────────────────

def is_discord_id(value: str) -> bool:
    v = value.strip()
    if not re.match(r"^\d{17,20}$", v):
        return False
    try:
        DISCORD_EPOCH = 1420070400000
        timestamp_ms  = (int(v) >> 22) + DISCORD_EPOCH
        created       = datetime.utcfromtimestamp(timestamp_ms / 1000)
        return created.year >= 2015
    except Exception:
        return False


# ─── Détection intelligente du type de requête ───────────────────────────────

def detect_query(q: str) -> tuple[str, dict]:
    q = q.strip()
    if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", q):
        return "email", {"email": q}
    phone = q.replace(" ", "").replace("-", "").replace(".", "")
    if re.match(r"^(\+33|0033|0)[0-9]{8,9}$", phone):
        return "phone", {"phone": phone}
    if re.match(r"^FR\w{23,}$", q.upper()):
        return "iban", {"iban": q.upper()}
    if re.match(r"^\d{14}$", q):
        return "siret", {"siret": q}
    if re.match(r"^\d{9}$", q):
        return "siren", {"siren": q}
    if re.match(r"^\d{13,15}$", q):
        return "nir", {"nir": q}
    if re.match(r"^[A-Z]{2}-?\d{3}-?[A-Z]{2}$", q.upper()):
        return "immat", {"immatriculation": q.upper().replace("-", "")}
    if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", q):
        return "ip", {"adresse_ip": q}
    if is_discord_id(q):
        return "discord_id", {"discord_id": q}
    return "text", {"q": q, "flexible": True}


# ─── API ──────────────────────────────────────────────────────────────────────

async def api_search(payload: dict) -> dict:
    headers = {
        "X-API-Key": BRIX_API_KEY,
        "Content-Type": "application/json",
        "User-Agent": "DiscordBot-BrixHub/1.0",
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{BRIX_API_URL}/search", json=payload, headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            resp.raise_for_status()
            return await resp.json()


async def api_reverse(kind: str, value: str) -> dict:
    headers = {"X-API-Key": BRIX_API_KEY, "User-Agent": "DiscordBot-BrixHub/1.0"}
    async with aiohttp.ClientSession() as session:
        async with session.get(
            f"{BRIX_API_URL}/lookup/{kind}/{value}", headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            resp.raise_for_status()
            return await resp.json()


# ─── Parser langage naturel (sans API) ───────────────────────────────────────

MOIS_FR = {
    "janvier":1,"février":2,"fevrier":2,"mars":3,"avril":4,"mai":5,"juin":6,
    "juillet":7,"août":8,"aout":8,"septembre":9,"octobre":10,"novembre":11,
    "décembre":12,"decembre":12,
}

def parse_natural_language(text: str) -> tuple[dict, str]:
    """
    Parse une phrase en langage naturel sans API.
    Exemples :
      "Trouve moi John Doe né le 2 mars 1990 à Paris"
      "Sophie Martin habitant Lyon, email sophie@mail.com"
      "jean.dupont@gmail.com plaque AB-123-CD"
    """
    payload: dict = {"flexible": True}
    labels: list[str] = []
    t = text.strip()

    # ── Date complète : "2 mars 1990", "14 juillet 1985" ──
    m = re.search(
        r"\b(\d{1,2})\s+(" + "|".join(MOIS_FR.keys()) + r")\s+(\d{4})\b",
        t, re.IGNORECASE
    )
    if m:
        j, mois_str, an = m.group(1), m.group(2).lower(), m.group(3)
        payload["date_naissance"] = f"{int(j):02d}/{MOIS_FR[mois_str]:02d}/{an}"
        labels.append(f"né le {j} {mois_str} {an}")
        t = t[:m.start()] + " " + t[m.end():]

    # ── Date JJ/MM/AAAA ──
    if "date_naissance" not in payload:
        m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", t)
        if m:
            payload["date_naissance"] = f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}"
            labels.append(f"né le {m.group(0)}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Année seule : "né en 1990" ──
    if "date_naissance" not in payload:
        m = re.search(r"\bn[ée]+e?\s+en\s+(\d{4})\b", t, re.IGNORECASE)
        if m:
            payload["annee_naissance"] = m.group(1)
            labels.append(f"né en {m.group(1)}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Email ──
    m = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", t)
    if m:
        payload["email"] = m.group(0)
        labels.append(m.group(0))
        t = t[:m.start()] + " " + t[m.end():]

    # ── Téléphone ──
    m = re.search(r"(\+33|0033|0)\d[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}[\s.\-]?\d{2}", t)
    if m:
        num = re.sub(r"[\s.\-]", "", m.group(0))
        payload["telephone"] = num
        labels.append(num)
        t = t[:m.start()] + " " + t[m.end():]

    # ── IP ──
    m = re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", t)
    if m:
        payload["adresse_ip"] = m.group(0)
        labels.append(m.group(0))
        t = t[:m.start()] + " " + t[m.end():]

    # ── IBAN ──
    m = re.search(r"\bFR[A-Z0-9]{23,}\b", t, re.IGNORECASE)
    if m:
        payload["iban"] = m.group(0).upper()
        labels.append(m.group(0).upper())
        t = t[:m.start()] + " " + t[m.end():]

    # ── SIRET (14 chiffres) ──
    m = re.search(r"\b\d{14}\b", t)
    if m:
        payload["siret"] = m.group(0)
        labels.append(f"SIRET:{m.group(0)}")
        t = t[:m.start()] + " " + t[m.end():]

    # ── SIREN (9 chiffres) ──
    if "siret" not in payload:
        m = re.search(r"\b\d{9}\b", t)
        if m:
            payload["siren"] = m.group(0)
            labels.append(f"SIREN:{m.group(0)}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Plaque immat ──
    m = re.search(r"\b[A-Z]{2}-?\d{3}-?[A-Z]{2}\b", t, re.IGNORECASE)
    if m:
        payload["immatriculation"] = m.group(0).upper().replace("-", "")
        labels.append(m.group(0).upper())
        t = t[:m.start()] + " " + t[m.end():]

    # ── Discord ID ──
    m = re.search(r"\b\d{17,20}\b", t)
    if m and is_discord_id(m.group(0)):
        payload["discord_id"] = m.group(0)
        labels.append(f"Discord:{m.group(0)}")
        t = t[:m.start()] + " " + t[m.end():]

    # ── Ville de naissance : "né(e) à X" AVANT le nettoyage ──
    m = re.search(
        r"\bn[ée]+e?\s+[àa]\s+([A-ZÀ-Ÿa-zà-ÿ\-]{2,}(?:\s+[A-ZÀ-Ÿa-zà-ÿ\-]{2,})?)",
        t, re.IGNORECASE
    )
    if m:
        ville_n = m.group(1).strip().rstrip(".,")
        mots_exclus = {"le","la","les","un","une","des","du","de","qui","que","et","ou"}
        if ville_n.lower() not in mots_exclus:
            payload["ville_naissance"] = ville_n.capitalize()
            labels.append(f"né à {ville_n.capitalize()}")
        t = t[:m.start()] + " " + t[m.end():]

    # ── Ville de résidence : "à X", "habitant à X", "vivant à X" ──
    if "ville" not in payload:
        m = re.search(
            r"(?:habitant\s+[àa]|vivant\s+[àa]|résidant\s+[àa]|demeurant\s+[àa]|domicilié\s+[àa])\s+"
            r"([A-ZÀ-Ÿa-zà-ÿ\-]{2,}(?:\s+[A-ZÀ-Ÿa-zà-ÿ\-]{2,})?)",
            t, re.IGNORECASE
        )
        if not m:
            # "à Paris" seul, mais pas "né à"
            m = re.search(
                r"(?<!\bn[ée]+e?\s)[àa]\s+([A-ZÀ-Ÿa-zà-ÿ\-]{3,}(?:\s+[A-ZÀ-Ÿa-zà-ÿ\-]{3,})?)",
                t, re.IGNORECASE
            )
        if m:
            ville_v = m.group(1).strip().rstrip(".,")
            mots_exclus = {"le","la","les","un","une","des","du","de","qui","que","et","ou","partir"}
            if ville_v.lower() not in mots_exclus and len(ville_v) > 2:
                payload["ville"] = ville_v.capitalize()
                labels.append(f"à {ville_v.capitalize()}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Nettoyage des mots parasites ──
    noise = (
        r"\b(trouve|trouver|cherche|chercher|recherche|rechercher|moi|svp|stp|"
        r"info|infos|sur|pour|avec|qui|s'appelle|sappelle|prénommé|prenomme|"
        r"nommé|nomme|personne|individu|homme|femme|monsieur|madame|le|la|les|"
        r"un|une|une|des|du|de|et|ou|au|aux|je|veux|veut|voudrais|besoin|"
        r"connaitre|connaitre|savoir|trouver|trouves)\b"
    )
    t = re.sub(noise, " ", t, flags=re.IGNORECASE)
    t = re.sub(r"[^\w\sÀ-ÿ\-]", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()

    # ── Prénom + Nom : tokens restants ──
    tokens = [
        tok for tok in re.split(r"[\s,;]+", t)
        if re.match(r"^[A-ZÀ-Ÿa-zà-ÿ\-]{2,}$", tok)
        and tok.lower() not in {"le","la","les","de","du","des","et","ou","au","aux"}
    ]
    if len(tokens) >= 2:
        payload["prenom"]      = tokens[0].capitalize()
        payload["nom_famille"] = tokens[1].upper()
        labels.insert(0, f"{tokens[0].capitalize()} {tokens[1].upper()}")
    elif len(tokens) == 1:
        payload["nom_famille"] = tokens[0].upper()
        labels.insert(0, tokens[0].upper())

    label = "  ·  ".join(labels) or text[:60]
    return payload, label


# ─── Utilitaires texte ────────────────────────────────────────────────────────

def build_fiche_lines(r: dict) -> list[str]:
    lines = []
    for key, lbl in DISPLAY:
        val = r.get(key)
        if val:
            lines.append(f"{lbl}:  {val}")
    sources = r.get("_sources", [])
    if sources:
        lines.append(f"🔗 Sources:  {' · '.join(sources)}")
    return lines


def fiche_to_copy_text(r: dict) -> str:
    lines = []
    for key, lbl in TXT_FIELDS:
        val = r.get(key)
        if val:
            lines.append(f"{lbl}: {val}")
    sources = r.get("_sources", [])
    if sources:
        lines.append(f"Sources: {', '.join(sources)}")
    lines.append(f"\n{FOOTER_CREDIT}")
    return "\n".join(lines)


def membres_to_copy_text(membres: list) -> str:
    parts = []
    for r in membres:
        prenom = r.get("prenom", "—")
        nom    = r.get("nom_famille", "—")
        role   = r.get("_role", "")
        header = f"# {prenom} {nom}"
        if role:
            header += f"  [{role}]"
        lines  = [header]
        for key, lbl in TXT_FIELDS:
            val = r.get(key)
            if val:
                lines.append(f"→ {lbl}: {val}")
        parts.append("\n".join(lines))
    parts.append(FOOTER_CREDIT)
    return "\n\n".join(parts)


def build_txt(label: str, results: list, meta: dict) -> str:
    now   = datetime.now().strftime("%d/%m/%Y %H:%M")
    total = meta.get("total", len(results))
    took  = meta.get("took_ms", "?")
    lines = [
        "╔══════════════════════════════════════════════╗",
        "║           MAKK LOOKUP  —  RAPPORT            ║",
        "╚══════════════════════════════════════════════╝",
        f"  Cible      : {label}",
        f"  Date       : {now}",
        f"  Résultats  : {total}",
        f"  Temps      : {took} ms",
        "",
        "═" * 48,
        "",
    ]
    for i, r in enumerate(results, 1):
        lines.append(f"  ┌─ FICHE {i} / {total}  {'─' * 28}")
        for key, lbl in TXT_FIELDS:
            val = r.get(key)
            if val:
                lines.append(f"  │  {lbl:<16}: {val}")
        src = r.get("_sources", [])
        if src:
            lines.append(f"  │  {'Sources':<16}: {', '.join(src)}")
        lines.append("  └" + "─" * 46)
        lines.append("")
    lines += ["═" * 48, f"  {FOOTER_CREDIT}", "═" * 48]
    return "\n".join(lines)


def build_approfondir_txt(membres: list) -> str:
    now   = datetime.now().strftime("%d/%m/%Y %H:%M")
    total = len(membres)
    lines = [
        "╔══════════════════════════════════════════════╗",
        "║         MAKK LOOKUP  —  FAMILLE              ║",
        "╚══════════════════════════════════════════════╝",
        f"  Membres    : {total}",
        f"  Date       : {now}",
        "",
        "═" * 48,
        "",
    ]
    for i, r in enumerate(membres, 1):
        prenom = r.get("prenom", "—")
        nom    = r.get("nom_famille", "—")
        role   = r.get("_role", "")
        header = f"  ┌─ {prenom} {nom}"
        if role:
            header += f"  [{role}]"
        header += f"  ({i}/{total})  {'─' * 10}"
        lines.append(header)
        for key, lbl in TXT_FIELDS:
            val = r.get(key)
            if val:
                lines.append(f"  │  {lbl:<16}: {val}")
        src = r.get("_sources", [])
        if src:
            lines.append(f"  │  {'Sources':<16}: {', '.join(src)}")
        lines.append("  └" + "─" * 46)
        lines.append("")
    lines += ["═" * 48, f"  {FOOTER_CREDIT}", "═" * 48]
    return "\n".join(lines)


def build_no_result_text(label: str) -> str:
    return f"❌ **Aucun résultat** pour `{label}`\nEssaie avec d'autres critères ou active la recherche flexible."


# ─── Embeds ───────────────────────────────────────────────────────────────────

def build_error_embed(titre: str, detail: str) -> discord.Embed:
    return discord.Embed(title=f"✗  {titre}", description=f"```{detail}```", color=RED)


def build_panel_embed() -> discord.Embed:
    embed = discord.Embed(
        title="✦  MAKK LOOKUP",
        description=(
            "Base de données de **14 milliards** de documents indexés.\n"
            "Retrouvez instantanément une personne à partir de n'importe quelle information.\n"
            "\u200b"
        ),
        color=GOLD,
    )
    embed.add_field(
        name="🔍  Recherche rapide",
        value="Tapez n'importe quoi — le bot détecte automatiquement :\nnom, email, téléphone, IBAN, SIRET, plaque, IP, **ID Discord**…",
        inline=False,
    )
    embed.add_field(
        name="🤖  Recherche AI",
        value="Décris en langage naturel ce que tu cherches :\n\"Trouve moi John Doe né le 2 mars 1990 à Paris\"\n\"Sophie Martin habitant Lyon, email sophie@mail.fr\"",
        inline=False,
    )
    embed.add_field(
        name="⚙️  Recherche avancée",
        value="Combinez plusieurs critères en même temps :\nprénom · nom · ville · année naissance · email · tél · adresse · IDs · pro · Discord",
        inline=False,
    )
    embed.add_field(
        name="📂  Données disponibles",
        value=(
            "👤 Identité — Nom · Prénom · Naissance · Genre\n"
            "📬 Contact — Email · Tél · Mobile · IP\n"
            "🏠 Adresse — Rue · Ville · CP · Région · Pays\n"
            "🪪 IDs — NIR · IBAN · BIC · SIRET · SIREN\n"
            "🚗 Véhicule — Plaque · VIN · Marque · Modèle\n"
            "💼 Pro — Société · Profession · Fonction\n"
            "🎮 Discord — ID Snowflake"
        ),
        inline=False,
    )
    embed.add_field(
        name="🔎  Approfondir",
        value=(
            "Sur chaque résultat, le bouton **Approfondir** trouve la famille :\n"
            "même email · même tél/mobile · même adresse exacte + ville\n"
            "Détection auto des **parents** (email/tél en commun + tranche d'âge).\n"
            "Export .txt + Copier disponibles sur chaque résultat et famille."
        ),
        inline=False,
    )
    embed.add_field(name="\u200b", value=f"-# 14 000 000 000 documents · {FOOTER_CREDIT}", inline=False)
    embed.set_image(url=BANNER)
    return embed


PER_PAGE = 1

def build_fiche_embed(r: dict, idx: int, total: int, took) -> discord.Embed:
    sources   = r.get("_sources", [])
    src_label = "  ·  ".join(s.upper() for s in sources) if sources else "MAKK LOOKUP"

    lines = [f"# {src_label}", ""]
    for key, lbl in TXT_FIELDS:
        val = r.get(key)
        if val:
            short = lbl.split(" ", 1)[-1] if " " in lbl else lbl
            lines.append(f"→ {short}: {val}")

    now    = datetime.now().strftime("Aujourd'hui à %H:%M")
    took_s = f"{took} ms" if str(took) != "?" else "—"

    embed = discord.Embed(
        description="```\n" + "\n".join(lines) + "\n```",
        color=GOLD,
    )
    embed.set_footer(text=f"Résultat {idx}/{total}  ·  {took_s}  ·  {now}")
    return embed


def build_page_embed(results: list, meta: dict, page: int) -> discord.Embed:
    total = meta.get("total", len(results))
    took  = meta.get("took_ms", "?")
    return build_fiche_embed(results[page], page + 1, total, took)


FAM_PER_PAGE = 10

# ─── Couleur de rôle famille ─────────────────────────────────────────────────

ROLE_EMOJI = {
    "👨 Père":    "👨",
    "👩 Mère":    "👩",
    "👦 Enfant":  "👦",
    "🧑 Fratrie": "🧑",
    "👪 Famille": "👪",
}

def build_approfondir_embed(membres: list, page: int) -> discord.Embed:
    total   = len(membres)
    n_pages = max(1, (total + FAM_PER_PAGE - 1) // FAM_PER_PAGE)
    start   = page * FAM_PER_PAGE
    slice_  = membres[start:start + FAM_PER_PAGE]

    embed = discord.Embed(
        title="👨‍👩‍👧‍👦  Membres de la famille",
        description=f"-# {total} membre(s) · Page {page+1}/{n_pages}",
        color=GOLD,
    )
    for i, r in enumerate(slice_, start + 1):
        prenom_f = r.get("prenom", "—")
        nom_f    = r.get("nom_famille", "—")
        role     = r.get("_role", "👪 Famille")
        lines    = build_fiche_lines(r)
        embed.add_field(
            name=f"{role}  {prenom_f} {nom_f}  ({i}/{total})",
            value="\n".join(lines) if lines else "—",
            inline=False,
        )
    embed.set_footer(text=f"MAKK LOOKUP · {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    return embed


# ─── Logique famille (RÉVISÉE) ────────────────────────────────────────────────
#
# Règles strictes :
#   INCLUS comme famille si :
#     1. Même email (au moins un email en commun)
#     2. Même téléphone OU mobile (croisé dans les deux sens)
#     3. Même adresse EXACTE + même ville (peu importe tél/email)
#
#   EXCLU :
#     - Même ville seule sans tél/email en commun → PAS famille
#     - Même nom seul → PAS famille
#     - Même adresse sans ville → PAS famille
#
# Détection des rôles :
#   Parent (père/mère) : email OU tél en commun + naissance entre 1950–1985
#     → Père si genre=M, Mère si genre=F, sinon "Parent"
#     → tranche 1950–1985 = adulte sans être grand-parent (né avant 1950)
#   Enfant : email OU tél en commun + naissance >= année_cible + 15
#   Fratrie : email OU tél en commun + naissance proche (±15 ans) de la cible

def _extract_year(dob: str | None) -> int | None:
    """Extrait l'année depuis JJ/MM/AAAA ou AAAA-MM-JJ ou AAAA."""
    if not dob:
        return None
    m = re.search(r"\b(19\d{2}|20\d{2})\b", dob)
    return int(m.group(1)) if m else None


def _get_nums(r: dict) -> set[str]:
    """Retourne l'ensemble des numéros (tél + mobile) d'une fiche."""
    return {v for k in ("telephone", "mobile") if (v := r.get(k))}


def _get_emails(r: dict) -> set[str]:
    """Retourne l'ensemble des emails d'une fiche (en minuscules)."""
    emails = set()
    if r.get("email"):
        emails.add(r["email"].lower())
    return emails


def _is_strict_family(candidate: dict, fiche: dict) -> bool:
    """
    Retourne True si le candidat est de la famille STRICTE de la fiche.
    Critères : email commun OU tél commun OU (adresse exacte + ville).
    """
    # Emails en commun
    if _get_emails(candidate) & _get_emails(fiche):
        return True
    # Numéros en commun (croisement tél/mobile)
    if _get_nums(candidate) & _get_nums(fiche):
        return True
    # Même adresse exacte + même ville
    adr_c = (candidate.get("adresse") or "").strip().lower()
    adr_f = (fiche.get("adresse") or "").strip().lower()
    vil_c = (candidate.get("ville") or "").strip().lower()
    vil_f = (fiche.get("ville") or "").strip().lower()
    if adr_c and adr_f and vil_c and vil_f and adr_c == adr_f and vil_c == vil_f:
        return True
    return False


def _detect_role(candidate: dict, fiche: dict) -> str:
    """
    Détecte le rôle du candidat par rapport à la fiche principale.
    Retourne une string avec emoji.
    """
    year_c = _extract_year(candidate.get("date_naissance"))
    year_f = _extract_year(fiche.get("date_naissance"))
    genre  = (candidate.get("genre") or candidate.get("civilite") or "").lower()

    has_contact = bool(
        (_get_emails(candidate) & _get_emails(fiche)) or
        (_get_nums(candidate) & _get_nums(fiche))
    )

    if year_c and has_contact:
        current_year = datetime.now().year
        age_c = current_year - year_c

        # Parent : né entre 1950 et 1985 (35-74 ans environ)
        # évite les grands-parents (nés avant 1950 → > 74 ans)
        if 1950 <= year_c <= 1985:
            if year_f and year_c < year_f - 14:  # au moins 15 ans de plus que la cible
                if "m" in genre or "mr" in genre or "monsieur" in genre or genre in ("m","mr","h","homme"):
                    return "👨 Père"
                elif "f" in genre or "mme" in genre or "madame" in genre or genre in ("f","mme","femme"):
                    return "👩 Mère"
                else:
                    return "👪 Parent"

        # Enfant : plus jeune que la cible d'au moins 15 ans ET né après 1985
        if year_f and year_c > year_f + 14 and year_c > 1985:
            return "👦 Enfant"

        # Fratrie : tranche d'âge proche (±15 ans)
        if year_f and abs(year_c - year_f) <= 15:
            return "🧑 Fratrie"

    # Même adresse uniquement → famille générique
    return "👪 Famille"


async def collect_famille(fiche: dict) -> list[dict]:
    """
    Collecte les membres de la famille STRICTE d'une fiche.
    Sources : même email, même tél/mobile, même adresse+ville.
    Détecte et tag les rôles (père, mère, enfant, fratrie).
    """
    prenom_f = fiche.get("prenom", "").lower()
    nom_f    = fiche.get("nom_famille", "").lower()
    candidats: dict[str, dict] = {}

    def add(r: dict):
        p   = r.get("prenom", "").lower()
        n   = r.get("nom_famille", "").lower()
        key = f"{p}|{n}"
        # Exclure la personne elle-même
        if key == f"{prenom_f}|{nom_f}":
            return
        if key and key not in candidats and _is_strict_family(r, fiche):
            role       = _detect_role(r, fiche)
            r["_role"] = role
            candidats[key] = r

    tasks = []

    # 1. Même email
    if fiche.get("email"):
        tasks.append(("reverse_email", fiche["email"]))
    # 2. Même téléphone
    if fiche.get("telephone"):
        tasks.append(("reverse_phone", fiche["telephone"]))
    # 3. Même mobile
    if fiche.get("mobile"):
        tasks.append(("reverse_phone", fiche["mobile"]))
    # 4. Même adresse exacte + ville
    if fiche.get("adresse") and fiche.get("ville"):
        tasks.append(("search_adresse", fiche))

    async def run_task(t):
        try:
            kind = t[0]
            if kind == "reverse_email":
                d = await api_reverse("email", t[1])
                return d.get("data", {}).get("results", [])
            elif kind == "reverse_phone":
                d = await api_reverse("phone", t[1])
                return d.get("data", {}).get("results", [])
            elif kind == "search_adresse":
                f = t[1]
                d = await api_search({"adresse": f["adresse"], "ville": f["ville"], "flexible": False})
                return d.get("data", {}).get("results", [])
        except Exception:
            return []

    results_list = await asyncio.gather(*[run_task(t) for t in tasks])
    for results in results_list:
        for r in results:
            add(r)

    # Tri : parents en premier, puis fratrie, puis enfants, puis générique
    order = {"👨 Père": 0, "👩 Mère": 1, "👪 Parent": 2, "🧑 Fratrie": 3, "👦 Enfant": 4, "👪 Famille": 5}
    return sorted(candidats.values(), key=lambda r: order.get(r.get("_role", "👪 Famille"), 5))


# ─── hide étendu ─────────────────────────────────────────────────────────────

async def hide_with_associates(prenom: str, nom: str) -> int:
    key = (prenom.strip().lower(), nom.strip().lower())
    hidden_names.add(key)
    count = 1
    try:
        data    = await api_search({"prenom": prenom, "nom_famille": nom, "flexible": False})
        results = data.get("data", {}).get("results", [])
        if not results:
            return count
        fiche   = results[0]
        membres = await collect_famille(fiche)
        for m in membres:
            p = m.get("prenom", "").strip().lower()
            n = m.get("nom_famille", "").strip().lower()
            if p and n and (p, n) not in hidden_names:
                hidden_names.add((p, n))
                count += 1
    except Exception:
        pass
    return count


# ─── FamilleView ─────────────────────────────────────────────────────────────

class FamilleView(discord.ui.View):
    def __init__(self, membres: list, label: str = "famille"):
        super().__init__(timeout=300)
        self.membres  = membres
        self.label    = label
        self.page     = 0
        self.n_pages  = max(1, (len(membres) + FAM_PER_PAGE - 1) // FAM_PER_PAGE)
        self._sync()

    def _sync(self):
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= self.n_pages - 1

    @discord.ui.button(emoji="⬅️", style=discord.ButtonStyle.secondary, custom_id="fv_prev")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        self._sync()
        await interaction.response.edit_message(embed=build_approfondir_embed(self.membres, self.page), view=self)

    @discord.ui.button(emoji="➡️", style=discord.ButtonStyle.secondary, custom_id="fv_next")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        self._sync()
        await interaction.response.edit_message(embed=build_approfondir_embed(self.membres, self.page), view=self)

    @discord.ui.button(label="Exporter .txt", style=discord.ButtonStyle.secondary, emoji="📄", custom_id="fv_export")
    async def export(self, interaction: discord.Interaction, button: discord.ui.Button):
        txt      = build_approfondir_txt(self.membres)
        filename = f"makklookup_{re.sub(r'[^a-z0-9]', '_', self.label.lower())[:30]}_famille.txt"
        file     = discord.File(fp=io.BytesIO(txt.encode("utf-8")), filename=filename)
        await interaction.response.send_message(file=file, ephemeral=True)

    @discord.ui.button(label="Copier tout", style=discord.ButtonStyle.secondary, emoji="📋", custom_id="fv_copy")
    async def copy(self, interaction: discord.Interaction, button: discord.ui.Button):
        txt    = membres_to_copy_text(self.membres)
        chunks = [txt[i:i+1900] for i in range(0, len(txt), 1900)]
        await interaction.response.send_message(content=f"```\n{chunks[0]}\n```", ephemeral=True)
        for chunk in chunks[1:]:
            await interaction.followup.send(content=f"```\n{chunk}\n```", ephemeral=True)


# ─── FicheSelectView ─────────────────────────────────────────────────────────

class FicheSelectView(discord.ui.View):
    def __init__(self, results: list):
        super().__init__(timeout=120)
        self.results = results

        options = []
        for i, r in enumerate(results[:25]):
            p    = r.get("prenom", "—")
            n    = r.get("nom_famille", "—")
            v    = r.get("ville", "")
            e    = r.get("email", "")
            desc = " · ".join(x for x in [v, e] if x)[:50]
            options.append(discord.SelectOption(
                label=f"{p} {n}"[:50],
                description=desc or "Pas de détails",
                value=str(i),
            ))

        select = discord.ui.Select(placeholder="Choisissez une fiche à approfondir…", options=options)
        select.callback = self.on_select
        self.add_item(select)

    async def on_select(self, interaction: discord.Interaction):
        idx   = int(interaction.data["values"][0])
        fiche = self.results[idx]
        await interaction.response.defer(ephemeral=True, thinking=True)
        await run_approfondir(interaction, fiche)


async def run_approfondir(interaction: discord.Interaction, fiche: dict):
    membres = await collect_famille(fiche)
    label   = f"{fiche.get('prenom', '')} {fiche.get('nom_famille', '')}".strip()

    if not membres:
        await interaction.followup.send(
            content="❌ Aucun membre de la famille trouvé.\n"
                    "-# Critères : email commun, téléphone commun, ou même adresse exacte.",
            ephemeral=True
        )
        return

    embed = build_approfondir_embed(membres, 0)
    view  = FamilleView(membres, label)
    await interaction.followup.send(embed=embed, view=view, ephemeral=True)


# ─── ResultView ──────────────────────────────────────────────────────────────

class ResultView(discord.ui.View):
    def __init__(self, txt_content: str, filename: str, results: list, meta: dict, label: str):
        super().__init__(timeout=300)
        self.txt_content = txt_content
        self.filename    = filename
        self.results     = results
        self.meta        = meta
        self.label       = label
        self.page        = 0
        self.n_pages     = len(results)
        self._sync_buttons()

    def _sync_buttons(self):
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= self.n_pages - 1

    @discord.ui.button(emoji="⬅️", style=discord.ButtonStyle.secondary, custom_id="rv_prev")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_page_embed(self.results, self.meta, self.page), view=self)

    @discord.ui.button(emoji="➡️", style=discord.ButtonStyle.secondary, custom_id="rv_next")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_page_embed(self.results, self.meta, self.page), view=self)

    @discord.ui.button(label="Approfondir", style=discord.ButtonStyle.primary, emoji="🔎", custom_id="rv_approf")
    async def approfondir(self, interaction: discord.Interaction, button: discord.ui.Button):
        fiche = self.results[self.page]
        if len(self.results) == 1:
            await interaction.response.defer(ephemeral=True, thinking=True)
            await run_approfondir(interaction, fiche)
        else:
            view = FicheSelectView(self.results)
            await interaction.response.send_message(
                content="**Quelle fiche voulez-vous approfondir ?**",
                view=view, ephemeral=True)

    @discord.ui.button(label="Exporter .txt", style=discord.ButtonStyle.secondary, emoji="📄", custom_id="rv_export")
    async def export(self, interaction: discord.Interaction, button: discord.ui.Button):
        file = discord.File(fp=io.BytesIO(self.txt_content.encode("utf-8")), filename=self.filename)
        await interaction.response.send_message(file=file, ephemeral=True)

    @discord.ui.button(label="Copier tout", style=discord.ButtonStyle.secondary, emoji="📋", custom_id="rv_copy")
    async def copy(self, interaction: discord.Interaction, button: discord.ui.Button):
        parts  = [fiche_to_copy_text(r) for r in self.results]
        txt    = "\n\n" + ("─" * 40) + "\n\n".join(parts)
        chunks = [txt[i:i+1900] for i in range(0, len(txt), 1900)]
        await interaction.response.send_message(content=f"```\n{chunks[0]}\n```", ephemeral=True)
        for chunk in chunks[1:]:
            await interaction.followup.send(content=f"```\n{chunk}\n```", ephemeral=True)


# ─── Logique centralisée ──────────────────────────────────────────────────────

async def do_lookup(interaction: discord.Interaction, payload: dict, label: str, slug: str):
    try:
        data = await api_search(payload)
    except aiohttp.ClientResponseError as e:
        logger.error(f"API error {e.status}: {e.message}")
        await interaction.followup.send(content=f"❌ Erreur API (code {e.status})", ephemeral=True); return
    except aiohttp.ServerTimeoutError:
        await interaction.followup.send(content="❌ L'API n'a pas répondu à temps.", ephemeral=True); return
    except Exception as e:
        logger.exception("Erreur lookup")
        await interaction.followup.send(content=f"❌ Erreur : {e}", ephemeral=True); return

    results = data.get("data", {}).get("results", [])
    meta    = data.get("meta", {})

    if not results:
        await interaction.followup.send(content=build_no_result_text(label), ephemeral=True); return

    embed    = build_page_embed(results, meta, 0)
    txt      = build_txt(label, results, meta)
    filename = f"makklookup_{slug}.txt"
    view     = ResultView(txt, filename, results, meta, label)
    await interaction.followup.send(embed=embed, view=view, ephemeral=True)


async def do_reverse(interaction: discord.Interaction, kind: str, value: str):
    try:
        data = await api_reverse(kind, value)
    except aiohttp.ClientResponseError as e:
        logger.error(f"API error {e.status}: {e.message}")
        await interaction.followup.send(content=f"❌ Erreur API (code {e.status})", ephemeral=True); return
    except aiohttp.ServerTimeoutError:
        await interaction.followup.send(content="❌ L'API n'a pas répondu à temps.", ephemeral=True); return
    except Exception as e:
        logger.exception("Erreur reverse")
        await interaction.followup.send(content=f"❌ Erreur : {e}", ephemeral=True); return

    results = data.get("data", {}).get("results", [])
    meta    = data.get("meta", {})
    label   = f"{kind.upper()} : {value}"

    if not results:
        await interaction.followup.send(content=build_no_result_text(label), ephemeral=True); return

    embed    = build_page_embed(results, meta, 0)
    txt      = build_txt(label, results, meta)
    filename = f"makklookup_reverse_{kind}_{value[:20]}.txt"
    view     = ResultView(txt, filename, results, meta, label)
    await interaction.followup.send(embed=embed, view=view, ephemeral=True)


# ─── Modals ───────────────────────────────────────────────────────────────────

class QuickSearchModal(discord.ui.Modal, title="MAKK — Recherche rapide"):
    query = discord.ui.TextInput(
        label="Recherche",
        placeholder="Jean Dupont Paris  ·  jean@mail.com  ·  0612345678  ·  ID Discord…",
        max_length=120,
    )
    flexible = discord.ui.TextInput(
        label="Flexible ? (oui / non)",
        placeholder="oui", required=False, max_length=3,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
        await interaction.response.defer(ephemeral=True, thinking=True)

        q    = self.query.value.strip()
        flex = (self.flexible.value or "oui").strip().lower() not in ("non", "no", "false", "0")

        if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", q):
            await do_reverse(interaction, "email", q); return
        phone = q.replace(" ", "").replace("-", "").replace(".", "")
        if re.match(r"^(\+33|0033|0)[0-9]{8,9}$", phone):
            await do_reverse(interaction, "phone", phone); return
        if re.match(r"^FR\w{23,}$", q.upper()):
            await do_reverse(interaction, "iban", q.upper()); return
        if re.match(r"^\d{14}$", q):
            await do_lookup(interaction, {"siret": q}, f"SIRET : {q}", f"siret_{q}"); return
        if re.match(r"^\d{9}$", q):
            await do_lookup(interaction, {"siren": q}, f"SIREN : {q}", f"siren_{q}"); return
        if re.match(r"^\d{13,15}$", q):
            await do_lookup(interaction, {"nir": q}, f"NIR : {q}", f"nir_{q}"); return
        if re.match(r"^[A-Z]{2}-?\d{3}-?[A-Z]{2}$", q.upper()):
            immat = q.upper().replace("-", "")
            await do_lookup(interaction, {"immatriculation": immat}, f"Plaque : {q.upper()}", f"immat_{immat}"); return
        if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", q):
            await do_lookup(interaction, {"adresse_ip": q}, f"IP : {q}", f"ip_{q}"); return
        if is_discord_id(q):
            await do_lookup(interaction, {"discord_id": q}, f"Discord ID : {q}", f"discord_{q}"); return

        tokens = [t for t in re.split(r"[\s,;]+", q) if t]
        payload: dict = {"flexible": flex}

        if len(tokens) == 1:
            payload["nom_famille"] = tokens[0].upper()
            label = tokens[0].upper()
        elif len(tokens) == 2:
            payload["prenom"]      = tokens[0].capitalize()
            payload["nom_famille"] = tokens[1].upper()
            label = f"{tokens[0].capitalize()} {tokens[1].upper()}"
        else:
            payload["prenom"]      = tokens[0].capitalize()
            payload["nom_famille"] = tokens[1].upper()
            payload["ville"]       = " ".join(tokens[2:]).capitalize()
            label = f"{tokens[0].capitalize()} {tokens[1].upper()}  ·  {payload['ville']}"

        prenom_v = payload.get("prenom", "")
        nom_v    = payload.get("nom_famille", "")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text(q), ephemeral=True); return

        slug = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


# ─── Modal Recherche AI 🤖 ────────────────────────────────────────────────────

class AISearchModal(discord.ui.Modal, title="MAKK — Recherche AI 🤖"):
    query = discord.ui.TextInput(
        label="Décris ce que tu cherches (langage naturel)",
        style=discord.TextStyle.paragraph,
        placeholder=(
            "Ex : \"Trouve moi John Doe né le 2 mars 1990 à Paris\"\n"
            "Ex : \"Sophie Martin habitant Lyon, email sophie@mail.fr\"\n"
            "Ex : \"Homme né en 1985 plaque AB-123-CD\""
        ),
        max_length=300,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
        await interaction.response.defer(ephemeral=True, thinking=True)

        raw     = self.query.value.strip()
        payload, label = parse_natural_language(raw)

        # Vérif : au moins un champ utile extrait
        useful_keys = {k for k in payload if k != "flexible"}
        if not useful_keys:
            await interaction.followup.send(
                content=(
                    "❌ Je n'ai pas pu extraire d'informations exploitables.\n"
                    "Essaie d'être plus précis : prénom, nom, date de naissance, ville, email…\n"
                    "-# Exemple : `John Doe né le 2 mars 1990 à Paris`"
                ),
                ephemeral=True
            ); return

        # Résumé de ce qui a été compris
        summary_lines = []
        field_labels = {
            "prenom": "Prénom", "nom_famille": "Nom", "date_naissance": "Naissance",
            "annee_naissance": "Année naiss.", "ville_naissance": "Ville naiss.",
            "ville": "Ville", "email": "Email", "telephone": "Téléphone",
            "adresse_ip": "IP", "iban": "IBAN", "siret": "SIRET",
            "immatriculation": "Plaque", "discord_id": "Discord ID",
            "siren": "SIREN", "adresse": "Adresse", "code_postal": "CP",
            "societe": "Société",
        }
        for key, lbl in field_labels.items():
            if key in payload:
                summary_lines.append(f"• {lbl} : `{payload[key]}`")

        logger.info(f"[AI Search] user={interaction.user.id} query={raw!r} → {payload}")

        prenom_v = payload.get("prenom", "")
        nom_v    = payload.get("nom_famille", "")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text(label), ephemeral=True); return

        slug = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


# ─── Recherche avancée — helper payload ──────────────────────────────────────

def _parse_advanced_payload(
    prenom: str, nom: str, ville: str, annee: str, email: str,
    telephone: str, adresse: str, cp: str, ids_raw: str, societe: str,
) -> tuple[dict, list[str]]:
    payload: dict = {"flexible": True}
    labels: list[str] = []

    if prenom := prenom.strip():
        payload["prenom"] = prenom.capitalize()
        labels.append(prenom.capitalize())
    if nom := nom.strip():
        payload["nom_famille"] = nom.upper()
        labels.append(nom.upper())
    if annee := annee.strip():
        if re.match(r"^\d{4}$", annee):
            payload["annee_naissance"] = annee
        elif re.match(r"^\d{2}/\d{2}/\d{4}$", annee):
            payload["date_naissance"] = annee

    if email := email.strip():
        if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            payload["email"] = email
            labels.append(email)
    if telephone := telephone.strip():
        num = telephone.replace(" ", "").replace("-", "").replace(".", "")
        if re.match(r"^(\+33|0033|0)[0-9]{8,9}$", num):
            payload["telephone"] = num
            labels.append(num)

    if ville := ville.strip():
        payload["ville"] = ville.capitalize()
        labels.append(ville.capitalize())
    if adresse := adresse.strip():
        payload["adresse"] = adresse
        labels.append(adresse)
    if cp := cp.strip():
        if re.match(r"^\d{4,5}$", cp):
            payload["code_postal"] = cp
            labels.append(cp)

    if ids_raw := ids_raw.strip():
        for p in re.split(r"[\s,;]+", ids_raw):
            if not p:
                continue
            pu = p.upper()
            if re.match(r"^FR\w{23,}$", pu):
                payload["iban"] = pu
            elif re.match(r"^\d{14}$", p):
                payload["siret"] = p
            elif re.match(r"^\d{9}$", p):
                payload["siren"] = p
            elif re.match(r"^\d{13,15}$", p):
                payload["nir"] = p
            elif re.match(r"^[A-Z]{2}-?\d{3}-?[A-Z]{2}$", pu):
                payload["immatriculation"] = pu
                labels.append(pu)
            elif is_discord_id(p):
                payload["discord_id"] = p
                labels.append(f"Discord:{p}")

    if societe := societe.strip():
        payload["societe"] = societe
        labels.append(societe)

    return payload, labels


# ─── Modal avancé — étape 2 ──────────────────────────────────────────────────

class AdvancedModal2(discord.ui.Modal, title="MAKK — Avancé (2/2)"):
    f_telephone = discord.ui.TextInput(
        label="📞 Téléphone / Mobile",
        placeholder="0612345678  ou  +33612345678",
        required=False, max_length=20,
    )
    f_adresse = discord.ui.TextInput(
        label="🏠 Adresse (rue)",
        placeholder="12 rue de la Paix",
        required=False, max_length=120,
    )
    f_cp = discord.ui.TextInput(
        label="↳ Code postal",
        placeholder="75001",
        required=False, max_length=10,
    )
    f_ids = discord.ui.TextInput(
        label="🪪 NIR · IBAN · SIRET · SIREN · Plaque · Discord",
        placeholder="AB-123-CD  ou  FR76…  ou  123456789012345678",
        required=False, max_length=100,
    )
    f_societe = discord.ui.TextInput(
        label="💼 Société",
        placeholder="Google",
        required=False, max_length=80,
    )

    def __init__(self, step1: dict):
        super().__init__()
        self._step1 = step1

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
        await interaction.response.defer(ephemeral=True, thinking=True)

        s = self._step1
        payload, labels = _parse_advanced_payload(
            prenom    = s.get("prenom", ""),
            nom       = s.get("nom", ""),
            ville     = s.get("ville", ""),
            annee     = s.get("annee", ""),
            email     = s.get("email", ""),
            telephone = self.f_telephone.value,
            adresse   = self.f_adresse.value,
            cp        = self.f_cp.value,
            ids_raw   = self.f_ids.value,
            societe   = self.f_societe.value,
        )

        if not labels and len(payload) <= 1:
            await interaction.followup.send(content="❌ Remplis au moins un champ.", ephemeral=True); return

        prenom_v = payload.get("prenom", "")
        nom_v    = payload.get("nom_famille", "")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text("  ·  ".join(labels)), ephemeral=True); return

        label = "  ·  ".join(labels) or "Recherche avancée"
        slug  = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


# ─── Vue intermédiaire étape 1 → étape 2 ─────────────────────────────────────

class AdvancedStep1View(discord.ui.View):
    def __init__(self, step1: dict):
        super().__init__(timeout=120)
        self._step1 = step1

    @discord.ui.button(label="🔍 Rechercher", style=discord.ButtonStyle.primary, custom_id="adv_search_now")
    async def search_now(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        s = self._step1
        payload, labels = _parse_advanced_payload(
            prenom=s.get("prenom",""), nom=s.get("nom",""), ville=s.get("ville",""),
            annee=s.get("annee",""), email=s.get("email",""),
            telephone="", adresse="", cp="", ids_raw="", societe="",
        )
        if not labels and len(payload) <= 1:
            await interaction.followup.send(content="❌ Remplis au moins un champ.", ephemeral=True); return
        prenom_v = payload.get("prenom",""); nom_v = payload.get("nom_famille","")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text("  ·  ".join(labels)), ephemeral=True); return
        label = "  ·  ".join(labels) or "Recherche avancée"
        slug  = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)

    @discord.ui.button(label="Continuer →", style=discord.ButtonStyle.secondary, custom_id="adv_step2")
    async def step2(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AdvancedModal2(self._step1))


# ─── Modal avancé — étape 1 ──────────────────────────────────────────────────

class AdvancedModal1(discord.ui.Modal, title="MAKK — Avancé (1/2)"):
    f_prenom = discord.ui.TextInput(
        label="👤 Prénom",
        placeholder="Jean",
        required=False, max_length=60,
    )
    f_nom = discord.ui.TextInput(
        label="👤 Nom de famille",
        placeholder="Dupont",
        required=False, max_length=60,
    )
    f_ville = discord.ui.TextInput(
        label="🏙 Ville",
        placeholder="Paris",
        required=False, max_length=80,
    )
    f_annee = discord.ui.TextInput(
        label="🎂 Année de naissance  (ou JJ/MM/AAAA)",
        placeholder="1985  ou  14/07/1985",
        required=False, max_length=12,
    )
    f_email = discord.ui.TextInput(
        label="📧 Email",
        placeholder="jean.dupont@gmail.com",
        required=False, max_length=120,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return

        step1 = {
            "prenom": self.f_prenom.value,
            "nom":    self.f_nom.value,
            "ville":  self.f_ville.value,
            "annee":  self.f_annee.value,
            "email":  self.f_email.value,
        }

        filled = [f"**{k.capitalize()}** : {v}" for k, v in step1.items() if v.strip()]
        desc   = "\n".join(filled) if filled else "*(aucun critère)*"
        embed  = discord.Embed(
            title="⚙️  Recherche avancée — étape 1 / 2",
            description=desc + "\n\n"
                "▸ **Rechercher** pour lancer avec ces critères.\n"
                "▸ **Continuer →** pour ajouter tél · adresse · IDs · société.",
            color=GOLD,
        )
        await interaction.response.send_message(embed=embed, view=AdvancedStep1View(step1), ephemeral=True)


# ─── PanelView ────────────────────────────────────────────────────────────────

class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Recherche rapide", style=discord.ButtonStyle.primary, emoji="🔍", custom_id="panel_quick")
    async def quick(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
        await interaction.response.send_modal(QuickSearchModal())

    @discord.ui.button(label="Recherche AI", style=discord.ButtonStyle.success, emoji="🤖", custom_id="panel_ai")
    async def ai_search(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
        await interaction.response.send_modal(AISearchModal())

    @discord.ui.button(label="Recherche avancée", style=discord.ButtonStyle.secondary, emoji="⚙️", custom_id="panel_advanced")
    async def advanced(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
        await interaction.response.send_modal(AdvancedModal1())


# ─── Slash commands ───────────────────────────────────────────────────────────

@bot.tree.command(name="panel", description="Déploie le panel Makk Lookup dans ce salon")
async def panel(interaction: discord.Interaction):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    await interaction.response.send_message(embed=build_panel_embed(), view=PanelView())


@bot.tree.command(name="lookup", description="Recherche directe intelligente")
@app_commands.describe(query="Nom, email, téléphone, IBAN, plaque, IP, Discord ID…")
async def lookup_cmd(interaction: discord.Interaction, query: str):
    if is_blocked(interaction.user.id):
        await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
    await interaction.response.defer(ephemeral=True, thinking=True)
    q = query.strip()
    kind, payload = detect_query(q)
    if kind in ("email", "phone"):
        val = payload.get("email") or payload.get("phone")
        await do_reverse(interaction, kind, val)
    elif kind == "discord_id":
        await do_lookup(interaction, payload, f"Discord ID : {q}", f"discord_{q}")
    else:
        label = q
        slug  = re.sub(r"[^a-z0-9]", "_", q.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


@bot.tree.command(name="ai", description="Recherche en langage naturel (sans API)")
@app_commands.describe(query="Ex: John Doe né le 2 mars 1990 à Paris")
async def ai_cmd(interaction: discord.Interaction, query: str):
    if is_blocked(interaction.user.id):
        await interaction.response.send_message(content="❌ Accès refusé.", ephemeral=True); return
    await interaction.response.defer(ephemeral=True, thinking=True)

    payload, label = parse_natural_language(query.strip())
    useful_keys = {k for k in payload if k != "flexible"}
    if not useful_keys:
        await interaction.followup.send(
            content="❌ Aucune information exploitable trouvée dans ta phrase.\nEssaie : `John Doe né le 2 mars 1990 à Paris`",
            ephemeral=True
        ); return

    prenom_v = payload.get("prenom", "")
    nom_v    = payload.get("nom_famille", "")
    if is_hidden(prenom_v, nom_v):
        await interaction.followup.send(content=build_no_result_text(label), ephemeral=True); return

    slug = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
    await do_lookup(interaction, payload, label, slug)


@bot.tree.command(name="hide", description="[ADMIN] Cache une personne + tous ses associés")
@app_commands.describe(prenom="Prénom", nom="Nom")
async def hide(interaction: discord.Interaction, prenom: str, nom: str):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    await interaction.response.defer(ephemeral=True, thinking=True)
    count = await hide_with_associates(prenom, nom)
    await interaction.followup.send(
        embed=discord.Embed(
            title="Nom(s) caché(s)",
            description=f"`{prenom.upper()} {nom.upper()}` masqué + **{count-1}** associé(s) cachés.",
            color=GOLD,
        ), ephemeral=True)


@bot.tree.command(name="unhide", description="[ADMIN] Révèle un nom caché")
@app_commands.describe(prenom="Prénom", nom="Nom")
async def unhide(interaction: discord.Interaction, prenom: str, nom: str):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    hidden_names.discard((prenom.strip().lower(), nom.strip().lower()))
    await interaction.response.send_message(
        embed=discord.Embed(title="Nom révélé", description=f"`{prenom.upper()} {nom.upper()}` consultable.", color=GREEN),
        ephemeral=True)


@bot.tree.command(name="hidelist", description="[ADMIN] Liste des noms cachés")
async def hidelist(interaction: discord.Interaction):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    desc = ("```\n" + "\n".join(f"{p.upper()} {n.upper()}" for p, n in sorted(hidden_names)) + "\n```") if hidden_names else "Aucun nom caché."
    await interaction.response.send_message(
        embed=discord.Embed(title=f"Noms cachés ({len(hidden_names)})", description=desc, color=GOLD),
        ephemeral=True)


@bot.tree.command(name="block", description="[ADMIN] Bloque un utilisateur")
@app_commands.describe(utilisateur="Utilisateur à bloquer")
async def block(interaction: discord.Interaction, utilisateur: discord.Member):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    blocked_users.add(utilisateur.id)
    await interaction.response.send_message(
        embed=discord.Embed(title="Utilisateur bloqué", description=f"`{utilisateur}` bloqué.", color=RED),
        ephemeral=True)


@bot.tree.command(name="unblock", description="[ADMIN] Débloque un utilisateur")
@app_commands.describe(utilisateur="Utilisateur à débloquer")
async def unblock(interaction: discord.Interaction, utilisateur: discord.Member):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    blocked_users.discard(utilisateur.id)
    await interaction.response.send_message(
        embed=discord.Embed(title="Utilisateur débloqué", description=f"`{utilisateur}` débloqué.", color=GREEN),
        ephemeral=True)


@bot.tree.command(name="blocklist", description="[ADMIN] Liste des utilisateurs bloqués")
async def blocklist(interaction: discord.Interaction):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="❌ Réservé aux admins.", ephemeral=True); return
    desc = ("```\n" + "\n".join(str(uid) for uid in blocked_users) + "\n```") if blocked_users else "Aucun utilisateur bloqué."
    await interaction.response.send_message(
        embed=discord.Embed(title=f"Bloqués ({len(blocked_users)})", description=desc, color=GOLD),
        ephemeral=True)


@bot.tree.command(name="ping", description="Latence du bot")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=discord.Embed(
            title="MAKK LOOKUP — Statut",
            description=f"```\nLatence : {round(bot.latency * 1000)} ms\n```",
            color=GOLD,
        ), ephemeral=True)


# ─── Events ───────────────────────────────────────────────────────────────────

@bot.event
async def on_ready():
    bot.add_view(PanelView())
    logger.info(f"Connecté : {bot.user} (id={bot.user.id})")
    try:
        synced = await bot.tree.sync()
        logger.info(f"{len(synced)} commande(s) synchronisée(s)")
    except Exception as e:
        logger.error(f"Sync échouée : {e}")
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name="/lookup | MAKK LOOKUP"))


if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)

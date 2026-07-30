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

GOLD  = discord.Color.from_rgb(255, 210, 0)
RED   = discord.Color.from_rgb(200, 40, 40)
GREEN = discord.Color.from_rgb(30, 200, 100)

BANNER = (
    "https://media.discordapp.net/attachments/1400771186580783185"
    "/1507780499593101372/MAKK.png?ex=6a132584&is=6a11d404"
    "&hm=d81c5f31c42a1701117a8d4cda3e5251f4bcc9ac2e30debea9d37b249f610587"
    "&=&format=webp&quality=lossless&width=1232&height=693"
)

FOOTER_CREDIT = "-- MAKK LOOKUP / @2xob - @pakitorplt / --"

MAKK_LOGO    = "https://media.discordapp.net/attachments/1507098325311160563/1532355827711610983/Makk_PFP.png?ex=6a6c8d13&is=6a6b3b93&hm=c9be1745e3be270ce0faf7dc476b5d0dcaed61597069da7c85a11fac0f77d866&=&format=webp&quality=lossless&width=768&height=768"

# Emojis serveur — format <:nom:id> ; le nom est ignoré par Discord, seul l'ID compte
EMOJI_LOOKUP      = "<:makkrapide:1510050020806627499>"    # bouton Recherche rapide
EMOJI_APPROFONDIR = "<:makkfamille:1510087891873693887>"   # bouton Approfondir
EMOJI_TITLE       = "<:makklogo:1510050193540780073>"      # titre panel
EMOJI_AI          = "<:makkai:1532362305558286406>"         # bouton Recherche AI
EMOJI_AVANCEE     = "<:makkavancee:1510411093846266017>"   # bouton Recherche avancee
EMOJI_MADE        = "<:makkstar:1510086545456103516>"       # made by footer
EMOJI_STATUS      = "<:makkstatus:1510050621435150489>"    # status panel
EMOJI_EXPORT      = "<:makkexport:1510086841645400176>"    # bouton exporter txt

ASCII_MAKK = (
    "███╗   ███╗ █████╗ ██╗  ██╗██╗  ██╗\n"
    "████╗ ████║██╔══██╗██║ ██╔╝██║ ██╔╝\n"
    "██╔████╔██║███████║█████╔╝ █████╔╝ \n"
    "██║╚██╔╝██║██╔══██║██╔═██╗ ██╔═██╗ \n"
    "██║ ╚═╝ ██║██║  ██║██║  ██╗██║  ██╗\n"
    "╚═╝     ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝\n"
    "██╗      ██████╗  ██████╗ ██╗  ██╗██╗   ██╗██████╗ \n"
    "██║     ██╔═══██╗██╔═══██╗██║ ██╔╝██║   ██║██╔══██╗\n"
    "██║     ██║   ██║██║   ██║█████╔╝ ██║   ██║██████╔╝\n"
    "██║     ██║   ██║██║   ██║██╔═██╗ ██║   ██║██╔═══╝ \n"
    "███████╗╚██████╔╝╚██████╔╝██║  ██╗╚██████╔╝██║     \n"
    "╚══════╝ ╚═════╝  ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝     "
)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ─── Champs ───────────────────────────────────────────────────────────────────

DISPLAY = [
    ("date_naissance",     "Naissance"),
    ("genre",              "Genre"),
    ("civilite",           "Civilite"),
    ("nom_naissance",      "Nom nais."),
    ("nom_affichage",      "Affichage"),
    ("nom_utilisateur",    "Login"),
    ("discord_id",         "Discord ID"),
    ("adresse",            "Adresse"),
    ("complement_adresse", "Complement"),
    ("code_postal",        "CP"),
    ("ville",              "Ville"),
    ("departement",        "Dep."),
    ("region",             "Region"),
    ("pays",               "Pays"),
    ("ville_naissance",    "Ville nais."),
    ("lieu_naissance",     "Lieu nais."),
    ("email",              "Email"),
    ("telephone",          "Telephone"),
    ("mobile",             "Mobile"),
    ("adresse_ip",         "IP"),
    ("nir",                "NIR"),
    ("iban",               "IBAN"),
    ("bic",                "BIC"),
    ("siret",              "SIRET"),
    ("siren",              "SIREN"),
    ("immatriculation",    "Immat."),
    ("vin_plaque",         "VIN/Plaque"),
    ("marque",             "Marque"),
    ("modele",             "Modele"),
    ("societe",            "Societe"),
    ("profession",         "Profession"),
    ("fonction",           "Fonction"),
]

TXT_FIELDS = [
    ("nom_famille","Nom"), ("prenom","Prenom"), ("nom_naissance","Nom naissance"),
    ("nom_affichage","Affichage"), ("nom_utilisateur","Login"), ("discord_id","Discord ID"),
    ("date_naissance","Naissance"), ("genre","Genre"), ("civilite","Civilite"),
    ("email","Email"), ("telephone","Telephone"), ("mobile","Mobile"), ("adresse_ip","IP"),
    ("adresse","Adresse"), ("complement_adresse","Complement"),
    ("code_postal","CP"), ("ville","Ville"), ("pays","Pays"),
    ("region","Region"), ("departement","Dep."),
    ("ville_naissance","Ville nais."), ("lieu_naissance","Lieu nais."),
    ("nir","NIR"), ("iban","IBAN"), ("bic","BIC"),
    ("siret","SIRET"), ("siren","SIREN"),
    ("immatriculation","Immat."), ("marque","Marque"), ("modele","Modele"), ("vin_plaque","VIN/Plaque"),
    ("societe","Societe"), ("profession","Profession"), ("fonction","Fonction"),
]

# ─── Guards ───────────────────────────────────────────────────────────────────

def is_admin(uid: int) -> bool:   return uid in ADMIN_IDS
def is_blocked(uid: int) -> bool: return uid in blocked_users
def is_hidden(prenom: str, nom: str) -> bool:
    return (prenom.strip().lower(), nom.strip().lower()) in hidden_names

# ─── Discord ID ───────────────────────────────────────────────────────────────

def is_discord_id(value: str) -> bool:
    v = value.strip()
    if not re.match(r"^\d{17,20}$", v):
        return False
    try:
        DISCORD_EPOCH = 1420070400000
        ts = (int(v) >> 22) + DISCORD_EPOCH
        return datetime.utcfromtimestamp(ts / 1000).year >= 2015
    except Exception:
        return False

# ─── Détection query ─────────────────────────────────────────────────────────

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

# ─── Parser langage naturel ───────────────────────────────────────────────────

MOIS_FR = {
    "janvier":1,"fevrier":2,"février":2,"mars":3,"avril":4,"mai":5,"juin":6,
    "juillet":7,"aout":8,"août":8,"septembre":9,"octobre":10,"novembre":11,
    "decembre":12,"décembre":12,
}

def parse_natural_language(text: str) -> tuple[dict, str]:
    """
    Parse une phrase en langage naturel avec tolérance aux fautes et variantes.
    Exemples supportés :
      - "John Doe ne le 2 mars 1990 a Paris"
      - "Trouve moi John Doe de Bagnolet c'est un 2009"
      - "Trouve moi Johna Doe sont c'est une 2000 elle est dans le 30"
      - "John Doe sa mere s'appelle Hafida"
      - "John Doe son frere Kevin"
      - "John Doe habitant Lyon email john@mail.fr"
    """
    payload: dict = {"flexible": True}
    labels: list[str] = []
    t = text.strip()

    # ── Membres de la famille ─────────────────────────────────────────────────
    # "son/sont/sa" + role + prénom (avec tolérance faute "sont" -> "son")
    famille_prenoms_exclus: set[str] = set()
    famille_noms_exclus:    set[str] = set()

    famille_patterns = [
        r"(?:s[ao]n?t?)\s+(?:m[eè]re|maman)\s+(?:s'?appelle|est|se nomme|prenom(?:me)?e?)\s+([A-ZÀ-Ÿa-zà-ÿ\-]+)",
        r"(?:s[ao]n?t?)\s+(?:p[eè]re|papa)\s+(?:s'?appelle|est|se nomme|prenom(?:me)?e?)\s+([A-ZÀ-Ÿa-zà-ÿ\-]+)",
        r"(?:s[ao]n?t?)\s+(?:grande?\s+)?(?:fr[eè]re|soeur|s[oœ]ur)\s+(?:s'?appelle|est|se nomme|prenom(?:me)?e?)\s+([A-ZÀ-Ÿa-zà-ÿ\-]+)",
        r"(?:s[ao]n?t?)\s+(?:petit(?:e)?\s+)?(?:fr[eè]re|soeur|s[oœ]ur)\s+(?:s'?appelle|est|se nomme|prenom(?:me)?e?)\s+([A-ZÀ-Ÿa-zà-ÿ\-]+)",
        # sans verbe : "sa mere Hafida", "son frere Kevin", "sont mere Hafida"
        r"(?:s[ao]n?t?)\s+(?:m[eè]re|maman|p[eè]re|papa|fr[eè]re|soeur|s[oœ]ur)\s+([A-ZÀ-Ÿa-zà-ÿ\-]{2,})",
    ]
    for pat in famille_patterns:
        fm = re.search(pat, t, re.IGNORECASE)
        if fm:
            famille_prenoms_exclus.add(fm.group(1).lower())
            t = t[:fm.start()] + " " + t[fm.end():]

    # ── Genre explicite : "il est" / "elle est" / "c'est un" / "c'est une" ───
    if re.search(r"\b(elle\s+est|c'?est\s+une|une\s+femme|genre\s*[:\-]?\s*f)\b", t, re.IGNORECASE):
        payload["genre"] = "F"
    elif re.search(r"\b(il\s+est|c'?est\s+un\b|un\s+homme|genre\s*[:\-]?\s*m)\b", t, re.IGNORECASE):
        payload["genre"] = "M"

    # ── Département : "dans le 30" / "dep 30" / "département 30" / "du 75" ──
    if "departement" not in payload:
        m = re.search(
            r"(?:dans\s+le\s+|dep[.\s]*|d[ée]p(?:artement)?[.\s]*|du\s+)"
            r"(\d{2,3})\b",
            t, re.IGNORECASE
        )
        if m:
            payload["departement"] = m.group(1)
            labels.append(f"dep. {m.group(1)}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Code postal : "75001" / "13000" ──
    if "code_postal" not in payload:
        m = re.search(r"\b(\d{5})\b", t)
        if m:
            payload["code_postal"] = m.group(1)
            labels.append(m.group(1))
            t = t[:m.start()] + " " + t[m.end():]

    # ── Annee : "c'est un 2009" / "c'est une 2000" / "née en 1990" / "en 2000"
    if "date_naissance" not in payload and "annee_naissance" not in payload:
        m = re.search(
            r"(?:c'?est\s+un[e]?\s+|il\s+est\s+de\s+|elle\s+est\s+de\s+|"
            r"n[ée]+e?\s+en\s+|de\s+(?:l'?ann[ée]e\s+)?|ann[ée]e\s+|"
            r"\ben\s+)"
            r"((?:19|20)\d{2})\b",
            t, re.IGNORECASE
        )
        if m:
            payload["annee_naissance"] = m.group(1)
            labels.append(f"ne en {m.group(1)}")
            t = t[:m.start()] + " " + t[m.end():]
        else:
            # Année seule sans préfixe mais plausible (ex: "2000" isolé)
            m = re.search(r"\b((?:19[4-9]\d|20[0-2]\d))\b", t)
            if m:
                payload["annee_naissance"] = m.group(1)
                labels.append(f"ne en {m.group(1)}")
                t = t[:m.start()] + " " + t[m.end():]

    # ── Date complete : "2 mars 1990" ──
    if "date_naissance" not in payload:
        mois_pattern = "|".join(MOIS_FR.keys())
        m = re.search(rf"\b(\d{{1,2}})\s+({mois_pattern})\s+(\d{{4}})\b", t, re.IGNORECASE)
        if m:
            j, mois_str, an = m.group(1), m.group(2).lower(), m.group(3)
            payload["date_naissance"] = f"{int(j):02d}/{MOIS_FR[mois_str]:02d}/{an}"
            labels.append(f"ne le {j} {mois_str} {an}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Date JJ/MM/AAAA ──
    if "date_naissance" not in payload:
        m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", t)
        if m:
            payload["date_naissance"] = f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}"
            labels.append(f"ne le {m.group(0)}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Email ──
    m = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", t)
    if m:
        payload["email"] = m.group(0)
        labels.append(m.group(0))
        t = t[:m.start()] + " " + t[m.end():]

    # ── Telephone ──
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

    # ── SIRET ──
    m = re.search(r"\b\d{14}\b", t)
    if m:
        payload["siret"] = m.group(0)
        labels.append(f"SIRET:{m.group(0)}")
        t = t[:m.start()] + " " + t[m.end():]

    # ── SIREN ──
    if "siret" not in payload:
        m = re.search(r"\b\d{9}\b", t)
        if m:
            payload["siren"] = m.group(0)
            labels.append(f"SIREN:{m.group(0)}")
            t = t[:m.start()] + " " + t[m.end():]

    # ── Plaque ──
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

    # ── Ville de naissance : "ne a X" ──
    m = re.search(
        r"\bne+e?\s+[àa]\s+([A-ZÀ-Ÿa-zà-ÿ\-]{2,}(?:\s+[A-ZÀ-Ÿa-zà-ÿ\-]{2,})?)",
        t, re.IGNORECASE
    )
    if m:
        vn = m.group(1).strip().rstrip(".,")
        if vn.lower() not in {"le","la","les","un","une","des","du","de"}:
            payload["ville_naissance"] = vn.capitalize()
            labels.append(f"ne a {vn.capitalize()}")
        t = t[:m.start()] + " " + t[m.end():]

    # ── Ville de residence ──
    # "de Bagnolet", "habitant Lyon", "a Lyon", "dans Lyon", "vivant a X"
    if "ville" not in payload:
        m = re.search(
            r"(?:habitant\s+(?:[àa]\s+)?|vivant\s+[àa]\s+|domicili[ée]\s+[àa]\s+"
            r"|r[ée]sidant\s+[àa]\s+|\bde\s+|\b[àa]\s+|\bdans\s+)"
            r"([A-ZÀ-Ÿa-zà-ÿ][A-ZÀ-Ÿa-zà-ÿ\-]{2,}(?:\s+[A-ZÀ-Ÿa-zà-ÿ\-]{2,})?)",
            t, re.IGNORECASE
        )
        if m:
            vv = m.group(1).strip().rstrip(".,")
            exclus = {
                "le","la","les","un","une","des","du","de","qui","que","et","ou",
                "partir","cause","moi","toi","lui","elle","nous","vous","eux",
                "trouve","trouver","cherche","rien","plus","moins","tout","quel",
            }
            if vv.lower() not in exclus and len(vv) >= 3:
                payload["ville"] = vv.capitalize()
                labels.append(f"a {vv.capitalize()}")
                t = t[:m.start()] + " " + t[m.end():]

    # ── Nettoyage mots parasites ──
    noise = (
        r"\b(trouve|trouver|cherche|chercher|recherche|rechercher|moi|svp|stp|"
        r"info|infos|sur|pour|avec|qui|s[ao]n?t?|sa|leur|c'?est|il|elle|"
        r"s'?appelle|sappelle|appelle|nomme|prenomme|"
        r"mere|maman|pere|papa|frere|soeur|"
        r"personne|individu|homme|femme|monsieur|madame|"
        r"le|la|les|un|une|des|du|de|et|ou|au|aux|dans|"
        r"je|veux|veut|voudrais|besoin|savoir|connaitre)\b"
    )
    t = re.sub(noise, " ", t, flags=re.IGNORECASE)
    t = re.sub(r"[^\w\sÀ-ÿ\-]", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()

    # ── Prenom + Nom depuis les tokens restants ──
    tokens = [
        tok for tok in re.split(r"[\s,;]+", t)
        if re.match(r"^[A-ZÀ-Ÿa-zà-ÿ\-]{2,}$", tok)
        and tok.lower() not in {"le","la","les","de","du","des","et","ou","au","aux","dans"}
        and tok.lower() not in famille_prenoms_exclus
        and tok.lower() not in famille_noms_exclus
    ]
    if len(tokens) >= 2:
        payload["prenom"]      = tokens[0].capitalize()
        payload["nom_famille"] = tokens[1].upper()
        labels.insert(0, f"{tokens[0].capitalize()} {tokens[1].upper()}")
    elif len(tokens) == 1:
        payload["nom_famille"] = tokens[0].upper()
        labels.insert(0, tokens[0].upper())

    label = "  .  ".join(labels) or text[:60]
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
        lines.append(f"Sources:  {' / '.join(sources)}")
    return lines

def fiche_to_copy_text(r: dict) -> str:
    lines = []
    role = r.get("_role", "")
    if role:
        lines.append(f"[ {role} ]")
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
        prenom = r.get("prenom", "-")
        nom    = r.get("nom_famille", "-")
        role   = r.get("_role", "Famille")
        lines  = [f"# {prenom} {nom}  [{role}]"]
        for key, lbl in TXT_FIELDS:
            val = r.get(key)
            if val:
                lines.append(f"  {lbl}: {val}")
        parts.append("\n".join(lines))
    parts.append(FOOTER_CREDIT)
    return "\n\n".join(parts)

def build_txt(label: str, results: list, meta: dict) -> str:
    now   = datetime.now().strftime("%d/%m/%Y %H:%M")
    total = meta.get("total", len(results))
    took  = meta.get("took_ms", "?")
    lines = [
        ASCII_MAKK,
        "",
        "=" * 50,
        f"  Cible     : {label}",
        f"  Date      : {now}",
        f"  Resultats : {total}",
        f"  Temps     : {took} ms",
        "",
        "-" * 50,
        "",
    ]
    for i, r in enumerate(results, 1):
        lines.append(f"  FICHE {i} / {total}")
        for key, lbl in TXT_FIELDS:
            val = r.get(key)
            if val:
                lines.append(f"    {lbl:<16}: {val}")
        src = r.get("_sources", [])
        if src:
            lines.append(f"    {'Sources':<16}: {', '.join(src)}")
        lines.append("")
    lines += ["=" * 50, f"  {FOOTER_CREDIT}", "=" * 50]
    return "\n".join(lines)

def build_approfondir_txt(membres: list) -> str:
    now   = datetime.now().strftime("%d/%m/%Y %H:%M")
    total = len(membres)
    lines = [
        ASCII_MAKK,
        "",
        "=" * 50,
        f"  Membres  : {total}",
        f"  Date     : {now}",
        "",
        "-" * 50,
        "",
    ]
    for i, r in enumerate(membres, 1):
        prenom = r.get("prenom", "-")
        nom    = r.get("nom_famille", "-")
        role   = r.get("_role", "Famille")
        lines.append(f"  {prenom} {nom}  [{role}]")
        for key, lbl in TXT_FIELDS:
            val = r.get(key)
            if val:
                lines.append(f"    {lbl:<16}: {val}")
        src = r.get("_sources", [])
        if src:
            lines.append(f"    {'Sources':<16}: {', '.join(src)}")
        lines.append("")
    lines += ["=" * 50, f"  {FOOTER_CREDIT}", "=" * 50]
    return "\n".join(lines)

def build_no_result_text(label: str) -> str:
    return f"Aucun resultat pour `{label}`."

# ─── Embeds ───────────────────────────────────────────────────────────────────

def build_panel_embed(latency_ms: int = 0) -> discord.Embed:
    embed = discord.Embed(
        title=f"MAKK LOOKUP  {EMOJI_TITLE}",
        description=(
            "Base de donnees de **14 milliards** de documents indexes.\n"
            "Retrouvez instantanement une personne a partir de n'importe quelle information.\n"
            "\u200b"
        ),
        color=GOLD,
    )
    embed.add_field(
        name="Recherche rapide",
        value="Tapez n'importe quoi — le bot detecte automatiquement :\nnom, email, telephone, IBAN, SIRET, plaque, IP, Discord ID…",
        inline=False,
    )
    embed.add_field(
        name="Recherche AI",
        value=(
            "Decris en langage naturel ce que tu cherches :\n"
            "• `John Doe ne le 2 mars 1990 a Paris`\n"
            "• `Trouve moi John Doe de Bagnolet c'est un 2009`\n"
            "• `John Doe sa mere s'appelle Hafida`\n"
            "• `John Doe son frere Kevin`\n"
            "Le bot parse ta phrase et trouve la personne automatiquement."
        ),
        inline=False,
    )
    embed.add_field(
        name="Recherche avancee",
        value="Combine plusieurs criteres : prenom, nom, ville, annee, email, tel, adresse, IDs, Discord…",
        inline=False,
    )
    embed.add_field(
        name="Donnees disponibles",
        value=(
            "Identite — Nom, Prenom, Naissance, Genre\n"
            "Contact — Email, Tel, Mobile, IP\n"
            "Adresse — Rue, Ville, CP, Region, Pays\n"
            "IDs — NIR, IBAN, BIC, SIRET, SIREN\n"
            "Vehicule — Plaque, VIN, Marque, Modele\n"
            "Pro — Societe, Profession, Fonction\n"
            "Discord — ID Snowflake"
        ),
        inline=False,
    )
    embed.add_field(
        name="Approfondir",
        value=(
            "Sur chaque resultat, le bouton Approfondir trouve la famille :\n"
            "meme email, telephone, ou meme adresse + meme nom de famille.\n"
            "Detection auto des roles : Pere, Mere, Frere, Soeur, Fils, Fille, etc."
        ),
        inline=False,
    )
    embed.add_field(
        name=f"{EMOJI_STATUS} Status du Makk",
        value=f"```\nBot      : En ligne\nLatence  : {latency_ms} ms\n```",
        inline=False,
    )
    embed.add_field(name="\u200b", value=f"-# 14 000 000 000 documents  |  {FOOTER_CREDIT}", inline=False)
    embed.add_field(name="\u200b", value=f"{EMOJI_MADE} made by 2xob x pakitorplt", inline=False)
    embed.set_image(url=BANNER)
    return embed

def build_fiche_embed(r: dict, idx: int, total: int, took) -> discord.Embed:
    sources   = r.get("_sources", [])
    src_label = "  /  ".join(s.upper() for s in sources) if sources else "MAKK LOOKUP"
    lines     = [f"# {src_label}", ""]
    for key, lbl in TXT_FIELDS:
        val = r.get(key)
        if val:
            short = lbl.split(" ", 1)[-1] if " " in lbl else lbl
            lines.append(f"{short}: {val}")
    now    = datetime.now().strftime("Aujourd'hui a %H:%M")
    took_s = f"{took} ms" if str(took) != "?" else "-"
    embed  = discord.Embed(
        description="```\n" + "\n".join(lines) + "\n```",
        color=GOLD,
    )
    embed.set_thumbnail(url=MAKK_LOGO)
    embed.set_footer(text=f"{took_s}  |  {now}")
    return embed

def build_page_embed(results: list, meta: dict, page: int) -> discord.Embed:
    total = meta.get("total", len(results))
    took  = meta.get("took_ms", "?")
    return build_fiche_embed(results[page], page + 1, total, took)

FAM_PER_PAGE = 8

# ─── Roles famille ────────────────────────────────────────────────────────────

ROLE_ORDER = {
    "Mere":                   0,
    "Pere":                   1,
    "Parent":                 2,
    "Grande soeur":           3,
    "Grand frere":            4,
    "Frere/Soeur aine(e)":   5,
    "Soeur":                  6,
    "Frere":                  7,
    "Frere/Soeur":            8,
    "Petite soeur":           9,
    "Petit frere":            10,
    "Frere/Soeur cadet(te)": 11,
    "Fille":                  12,
    "Fils":                   13,
    "Enfant":                 14,
    "Famille (F)":            15,
    "Famille (M)":            16,
    "Famille":                17,
}

def _extract_year(dob: str | None) -> int | None:
    if not dob:
        return None
    m = re.search(r"\b(19\d{2}|20\d{2})\b", dob)
    return int(m.group(1)) if m else None

def _get_nums(r: dict) -> set[str]:
    return {v for k in ("telephone", "mobile") if (v := r.get(k))}

def _get_emails(r: dict) -> set[str]:
    return {r["email"].lower()} if r.get("email") else set()

def _normalize_adresse(r: dict) -> str | None:
    """Retourne une clé normalisée adresse+CP+ville, ou None si manquant."""
    adr  = (r.get("adresse") or "").strip().lower()
    cp   = (r.get("code_postal") or "").strip()
    ville = (r.get("ville") or "").strip().lower()
    if adr and (cp or ville):
        return f"{adr}|{cp}|{ville}"
    return None

def _shares_contact(c: dict, f: dict) -> bool:
    """
    Un candidat est considéré membre de la famille si :
      - même email  OU  même numéro de téléphone
      - OU : même adresse (rue+CP/ville) ET même nom de famille
    Si même adresse mais noms différents => pas famille (coloc, etc.)
    """
    # Email commun
    if _get_emails(c) & _get_emails(f):
        return True
    # Numéro commun
    if _get_nums(c) & _get_nums(f):
        return True
    # Même adresse + même nom de famille
    adr_c = _normalize_adresse(c)
    adr_f = _normalize_adresse(f)
    if adr_c and adr_f and adr_c == adr_f:
        nom_c = (c.get("nom_famille") or "").strip().lower()
        nom_f = (f.get("nom_famille") or "").strip().lower()
        if nom_c and nom_f and nom_c == nom_f:
            return True
    return False

def _detect_genre(candidate: dict) -> str:
    raw = (candidate.get("genre") or candidate.get("civilite") or "").strip().lower()
    if raw in ("f", "femme", "féminin", "feminin", "mme", "madame", "mme.", "w", "woman", "female"):
        return "F"
    if raw in ("m", "homme", "masculin", "mr", "mr.", "m.", "monsieur", "man", "male", "h"):
        return "M"
    if any(x in raw for x in ("madame", "féminin", "feminin", "woman", "female")):
        return "F"
    if any(x in raw for x in ("monsieur", "masculin", "man", "male")):
        return "M"
    prenom = (candidate.get("prenom") or "").strip().lower()
    prenoms_f = {
        "marie","sophie","julie","camille","laura","sarah","emma","lea","alice","chloe",
        "charlotte","amelie","lucie","claire","manon","pauline","elodie","inès","ines",
        "marine","isabelle","nathalie","sandrine","valerie","stephanie","catherine",
        "anne","helene","sylvie","monique","nicole","martine","brigitte","jacqueline",
        "françoise","francoise","christiane","danielle","nadine","patricia","veronique",
        "aurelie","anaïs","anais","justine","oceane","elise","mathilde","margot",
        "noemie","jade","lola","eva","zoe","iris","luna","lou","lilou",
    }
    prenoms_m = {
        "jean","pierre","paul","nicolas","thomas","julien","alexandre","david","marc",
        "philippe","patrick","christian","michel","alain","bruno","eric","frederic",
        "olivier","stephane","laurent","vincent","sebastien","romain","maxime","kevin",
        "quentin","florian","mathieu","antoine","clement","guillaume","arnaud","xavier",
        "baptiste","francois","charles","henri","louis","lucien","gerard","claude",
        "daniel","andre","rene","roger","gaston","leon","raymond","victor","yves",
        "theo","hugo","lucas","enzo","noah","ethan","noel","edouard","gabriel",
    }
    if prenom in prenoms_f:
        return "F"
    if prenom in prenoms_m:
        return "M"
    return ""


def _detect_role(candidate: dict, fiche: dict) -> str:
    year_c = _extract_year(candidate.get("date_naissance"))
    year_f = _extract_year(fiche.get("date_naissance"))
    genre  = _detect_genre(candidate)

    if year_c and year_f:
        diff = year_f - year_c  # positif = candidat plus vieux que la cible

        # Parent : candidat 18-60 ans de plus, né entre 1930 et 1990
        if 18 <= diff <= 60 and 1930 <= year_c <= 1990:
            if genre == "F":   return "Mere"
            elif genre == "M": return "Pere"
            else:              return "Parent"

        # Enfant : candidat 18-50 ans de moins que la cible
        if -50 <= diff <= -18 and year_c >= 1980:
            if genre == "F":   return "Fille"
            elif genre == "M": return "Fils"
            else:              return "Enfant"

        # Frere/soeur : meme generation (±17 ans)
        if abs(diff) <= 17:
            if diff > 2:
                return "Grande soeur" if genre == "F" else ("Grand frere" if genre == "M" else "Frere/Soeur aine(e)")
            elif diff < -2:
                return "Petite soeur" if genre == "F" else ("Petit frere" if genre == "M" else "Frere/Soeur cadet(te)")
            else:
                return "Soeur" if genre == "F" else ("Frere" if genre == "M" else "Frere/Soeur")

    if genre == "F": return "Famille (F)"
    if genre == "M": return "Famille (M)"
    return "Famille"

# ─── Collecte famille ─────────────────────────────────────────────────────────

async def collect_famille(fiche: dict) -> list[dict]:
    prenom_f = fiche.get("prenom", "").lower()
    nom_f    = fiche.get("nom_famille", "").lower()
    candidats: dict[str, dict] = {}

    def add(r: dict):
        p   = r.get("prenom", "").lower()
        n   = r.get("nom_famille", "").lower()
        key = f"{p}|{n}"
        if key == f"{prenom_f}|{nom_f}" or not key:
            return
        if key in candidats:
            return
        # Filtre strict : même adresse+nom OU même email OU même téléphone
        # Même adresse seule sans même nom => pas famille (coloc)
        if not _shares_contact(r, fiche):
            return
        r["_role"] = _detect_role(r, fiche)
        candidats[key] = r

    # ── Sources de recherche ──────────────────────────────────────────────────
    tasks_reverse = []
    if fiche.get("email"):
        tasks_reverse.append(("email", fiche["email"]))
    if fiche.get("telephone"):
        tasks_reverse.append(("phone", fiche["telephone"]))
    if fiche.get("mobile"):
        tasks_reverse.append(("phone", fiche["mobile"]))

    async def run_reverse(kind, value):
        try:
            d = await api_reverse(kind, value)
            return d.get("data", {}).get("results", [])
        except Exception:
            return []

    # ── Recherche par adresse + nom de famille ────────────────────────────────
    async def run_adresse_nom():
        adr  = (fiche.get("adresse") or "").strip()
        nom  = (fiche.get("nom_famille") or "").strip()
        cp   = (fiche.get("code_postal") or "").strip()
        if not adr or not nom:
            return []
        payload = {"adresse": adr, "nom_famille": nom, "flexible": False}
        if cp:
            payload["code_postal"] = cp
        try:
            d = await api_search(payload)
            return d.get("data", {}).get("results", [])
        except Exception:
            return []

    # Lancer toutes les recherches en parallèle
    all_results = await asyncio.gather(
        *[run_reverse(k, v) for k, v in tasks_reverse],
        run_adresse_nom(),
    )
    for results in all_results:
        for r in results:
            add(r)

    return sorted(candidats.values(), key=lambda r: ROLE_ORDER.get(r.get("_role", "Famille"), 99))

# ─── Approfondir embed ────────────────────────────────────────────────────────

def build_approfondir_embed(membres: list, page: int) -> discord.Embed:
    total   = len(membres)
    n_pages = max(1, (total + FAM_PER_PAGE - 1) // FAM_PER_PAGE)
    start   = page * FAM_PER_PAGE
    slice_  = membres[start:start + FAM_PER_PAGE]

    embed = discord.Embed(
        title="Famille",
        description=f"{total} membre(s)  |  Page {page+1}/{n_pages}",
        color=GOLD,
    )
    for i, r in enumerate(slice_, start + 1):
        prenom_f = r.get("prenom", "-")
        nom_f    = r.get("nom_famille", "-")
        role     = r.get("_role", "Famille")
        lines    = build_fiche_lines(r)
        embed.add_field(
            name=f"[{role}]  {prenom_f} {nom_f}",
            value="\n".join(lines) if lines else "-",
            inline=False,
        )
    embed.set_footer(text=f"MAKK LOOKUP  |  {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    return embed

# ─── hide ─────────────────────────────────────────────────────────────────────

async def hide_with_associates(prenom: str, nom: str) -> int:
    key = (prenom.strip().lower(), nom.strip().lower())
    hidden_names.add(key)
    count = 1
    try:
        data    = await api_search({"prenom": prenom, "nom_famille": nom, "flexible": False})
        results = data.get("data", {}).get("results", [])
        if results:
            membres = await collect_famille(results[0])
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
        self.membres = membres
        self.label   = label
        self.page    = 0
        self.n_pages = max(1, (len(membres) + FAM_PER_PAGE - 1) // FAM_PER_PAGE)
        self._sync()

    def _sync(self):
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= self.n_pages - 1

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary, custom_id="fv_prev")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1; self._sync()
        await interaction.response.edit_message(embed=build_approfondir_embed(self.membres, self.page), view=self)

    @discord.ui.button(label=">", style=discord.ButtonStyle.secondary, custom_id="fv_next")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1; self._sync()
        await interaction.response.edit_message(embed=build_approfondir_embed(self.membres, self.page), view=self)

    @discord.ui.button(label="Exporter .txt", emoji=discord.PartialEmoji.from_str(EMOJI_EXPORT), style=discord.ButtonStyle.secondary, custom_id="fv_export")
    async def export(self, interaction: discord.Interaction, button: discord.ui.Button):
        txt      = build_approfondir_txt(self.membres)
        filename = f"makklookup_{re.sub(r'[^a-z0-9]', '_', self.label.lower())[:30]}_famille.txt"
        file     = discord.File(fp=io.BytesIO(txt.encode("utf-8")), filename=filename)
        await interaction.response.send_message(file=file, ephemeral=True)

    @discord.ui.button(label="Copier tout", style=discord.ButtonStyle.secondary, custom_id="fv_copy")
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
            p    = r.get("prenom", "-")
            n    = r.get("nom_famille", "-")
            v    = r.get("ville", "")
            e    = r.get("email", "")
            desc = " / ".join(x for x in [v, e] if x)[:50]
            options.append(discord.SelectOption(
                label=f"{p} {n}"[:50],
                description=desc or "Pas de details",
                value=str(i),
            ))
        select = discord.ui.Select(placeholder="Choisissez une fiche...", options=options)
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
        await interaction.followup.send(content="Aucun membre de la famille trouve.", ephemeral=True)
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

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary, custom_id="rv_prev")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1; self._sync_buttons()
        await interaction.response.edit_message(embed=build_page_embed(self.results, self.meta, self.page), view=self)

    @discord.ui.button(label=">", style=discord.ButtonStyle.secondary, custom_id="rv_next")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1; self._sync_buttons()
        await interaction.response.edit_message(embed=build_page_embed(self.results, self.meta, self.page), view=self)

    @discord.ui.button(label="Approfondir", emoji=discord.PartialEmoji.from_str(EMOJI_APPROFONDIR), style=discord.ButtonStyle.secondary, custom_id="rv_approf")
    async def approfondir(self, interaction: discord.Interaction, button: discord.ui.Button):
        fiche = self.results[self.page]
        if len(self.results) == 1:
            await interaction.response.defer(ephemeral=True, thinking=True)
            await run_approfondir(interaction, fiche)
        else:
            view = FicheSelectView(self.results)
            await interaction.response.send_message(content="Quelle fiche voulez-vous approfondir ?", view=view, ephemeral=True)

    @discord.ui.button(label="Exporter .txt", emoji=discord.PartialEmoji.from_str(EMOJI_EXPORT), style=discord.ButtonStyle.secondary, custom_id="rv_export")
    async def export(self, interaction: discord.Interaction, button: discord.ui.Button):
        file = discord.File(fp=io.BytesIO(self.txt_content.encode("utf-8")), filename=self.filename)
        await interaction.response.send_message(file=file, ephemeral=True)

    @discord.ui.button(label="Copier tout", style=discord.ButtonStyle.secondary, custom_id="rv_copy")
    async def copy(self, interaction: discord.Interaction, button: discord.ui.Button):
        parts  = [fiche_to_copy_text(r) for r in self.results]
        txt    = ("\n\n" + "-" * 40 + "\n\n").join(parts)
        chunks = [txt[i:i+1900] for i in range(0, len(txt), 1900)]
        await interaction.response.send_message(content=f"```\n{chunks[0]}\n```", ephemeral=True)
        for chunk in chunks[1:]:
            await interaction.followup.send(content=f"```\n{chunk}\n```", ephemeral=True)

# ─── Logique centralisee ──────────────────────────────────────────────────────

async def do_lookup(interaction: discord.Interaction, payload: dict, label: str, slug: str):
    # Nettoie le payload : retire valeurs vides/None et clés non supportées par l'API
    INVALID_KEYS = {"q"}
    payload = {k: v for k, v in payload.items()
               if v is not None and v != "" and k not in INVALID_KEYS}
    logger.info(f"[do_lookup] user={interaction.user.id}  label={label!r}  payload={payload}")
    try:
        data = await api_search(payload)
    except aiohttp.ClientResponseError as e:
        logger.error(f"[do_lookup] API {e.status}: {e.message}  payload={payload}")
        await interaction.followup.send(content=f"Erreur API (code {e.status})", ephemeral=True); return
    except aiohttp.ServerTimeoutError:
        await interaction.followup.send(content="L'API n'a pas repondu a temps.", ephemeral=True); return
    except Exception as e:
        logger.error(f"[do_lookup] Exception: {e}  payload={payload}")
        await interaction.followup.send(content=f"Erreur : {e}", ephemeral=True); return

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
    logger.info(f"[do_reverse] user={interaction.user.id}  kind={kind}  value={value!r}")
    try:
        data = await api_reverse(kind, value)
    except aiohttp.ClientResponseError as e:
        logger.error(f"[do_reverse] API {e.status}: {e.message}")
        await interaction.followup.send(content=f"Erreur API (code {e.status})", ephemeral=True); return
    except aiohttp.ServerTimeoutError:
        await interaction.followup.send(content="L'API n'a pas repondu a temps.", ephemeral=True); return
    except Exception as e:
        logger.error(f"[do_reverse] Exception: {e}")
        await interaction.followup.send(content=f"Erreur : {e}", ephemeral=True); return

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

class QuickSearchModal(discord.ui.Modal, title="MAKK - Recherche rapide"):
    query = discord.ui.TextInput(
        label="Recherche",
        placeholder="Jean Dupont Paris  /  jean@mail.com  /  0612345678  /  Discord ID...",
        max_length=120,
    )
    flexible = discord.ui.TextInput(
        label="Flexible ? (oui / non)",
        placeholder="oui", required=False, max_length=3,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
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
            payload["nom_famille"] = tokens[0].upper(); label = tokens[0].upper()
        elif len(tokens) == 2:
            payload["prenom"] = tokens[0].capitalize(); payload["nom_famille"] = tokens[1].upper()
            label = f"{tokens[0].capitalize()} {tokens[1].upper()}"
        else:
            payload["prenom"] = tokens[0].capitalize(); payload["nom_famille"] = tokens[1].upper()
            payload["ville"]  = " ".join(tokens[2:]).capitalize()
            label = f"{tokens[0].capitalize()} {tokens[1].upper()}  /  {payload['ville']}"

        prenom_v = payload.get("prenom", ""); nom_v = payload.get("nom_famille", "")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text(q), ephemeral=True); return
        slug = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


class AISearchModal(discord.ui.Modal, title="MAKK - Recherche AI"):
    query = discord.ui.TextInput(
        label="Decris ce que tu cherches",
        style=discord.TextStyle.paragraph,
        placeholder="Ex : John Doe de Bagnolet c'est un 2009 / sa mere Hafida",
        max_length=300,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
        await interaction.response.defer(ephemeral=True, thinking=True)

        raw            = self.query.value.strip()
        payload, label = parse_natural_language(raw)

        # Retire les valeurs vides, None, ET la clé "q" (non supportée par l'API)
        INVALID_KEYS = {"q"}
        payload = {k: v for k, v in payload.items()
                   if v is not None and v != "" and k not in INVALID_KEYS}

        useful_keys = {k for k in payload if k != "flexible"}
        if not useful_keys:
            await interaction.followup.send(
                content=(
                    "Je n'ai pas pu extraire d'informations exploitables.\n"
                    "Essaie : `John Doe ne le 2 mars 1990 a Paris`\n"
                    "Ou : `John Doe de Bagnolet c'est un 2009`"
                ),
                ephemeral=True
            ); return

        prenom_v = payload.get("prenom", "")
        nom_v    = payload.get("nom_famille", "")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text(label), ephemeral=True); return

        logger.info(f"[AI] user={interaction.user.id}  query={raw!r}  payload={payload}")
        slug = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


# ─── Recherche avancee ────────────────────────────────────────────────────────

def _parse_advanced_payload(
    prenom, nom, ville, annee, email, telephone, adresse, cp, ids_raw, societe
) -> tuple[dict, list[str]]:
    payload: dict = {"flexible": True}
    labels: list[str] = []

    if prenom := prenom.strip():
        payload["prenom"] = prenom.capitalize(); labels.append(prenom.capitalize())
    if nom := nom.strip():
        payload["nom_famille"] = nom.upper(); labels.append(nom.upper())
    if annee := annee.strip():
        if re.match(r"^\d{4}$", annee):
            payload["annee_naissance"] = annee
        elif re.match(r"^\d{2}/\d{2}/\d{4}$", annee):
            payload["date_naissance"] = annee
    if email := email.strip():
        if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            payload["email"] = email; labels.append(email)
    if telephone := telephone.strip():
        num = telephone.replace(" ", "").replace("-", "").replace(".", "")
        if re.match(r"^(\+33|0033|0)[0-9]{8,9}$", num):
            payload["telephone"] = num; labels.append(num)
    if ville := ville.strip():
        payload["ville"] = ville.capitalize(); labels.append(ville.capitalize())
    if adresse := adresse.strip():
        payload["adresse"] = adresse; labels.append(adresse)
    if cp := cp.strip():
        if re.match(r"^\d{4,5}$", cp):
            payload["code_postal"] = cp; labels.append(cp)
    if ids_raw := ids_raw.strip():
        for p in re.split(r"[\s,;]+", ids_raw):
            if not p: continue
            pu = p.upper()
            if re.match(r"^FR\w{23,}$", pu):   payload["iban"] = pu
            elif re.match(r"^\d{14}$", p):       payload["siret"] = p
            elif re.match(r"^\d{9}$", p):        payload["siren"] = p
            elif re.match(r"^\d{13,15}$", p):    payload["nir"] = p
            elif re.match(r"^[A-Z]{2}-?\d{3}-?[A-Z]{2}$", pu):
                payload["immatriculation"] = pu; labels.append(pu)
            elif is_discord_id(p):
                payload["discord_id"] = p; labels.append(f"Discord:{p}")
    if societe := societe.strip():
        payload["societe"] = societe; labels.append(societe)

    return payload, labels


class AdvancedModal2(discord.ui.Modal, title="MAKK - Avance (2/2)"):
    f_telephone = discord.ui.TextInput(label="Telephone / Mobile", placeholder="0612345678", required=False, max_length=20)
    f_adresse   = discord.ui.TextInput(label="Adresse (rue)", placeholder="12 rue de la Paix", required=False, max_length=120)
    f_cp        = discord.ui.TextInput(label="Code postal", placeholder="75001", required=False, max_length=10)
    f_ids       = discord.ui.TextInput(label="NIR / IBAN / SIRET / SIREN / Plaque / Discord", placeholder="AB-123-CD  ou  FR76...", required=False, max_length=100)
    f_societe   = discord.ui.TextInput(label="Societe", placeholder="Google", required=False, max_length=80)

    def __init__(self, step1: dict):
        super().__init__(); self._step1 = step1

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
        await interaction.response.defer(ephemeral=True, thinking=True)
        s = self._step1
        payload, labels = _parse_advanced_payload(
            s.get("prenom",""), s.get("nom",""), s.get("ville",""), s.get("annee",""), s.get("email",""),
            self.f_telephone.value, self.f_adresse.value, self.f_cp.value, self.f_ids.value, self.f_societe.value,
        )
        if not labels and len(payload) <= 1:
            await interaction.followup.send(content="Remplis au moins un champ.", ephemeral=True); return
        prenom_v = payload.get("prenom",""); nom_v = payload.get("nom_famille","")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text("  /  ".join(labels)), ephemeral=True); return
        label = "  /  ".join(labels) or "Recherche avancee"
        slug  = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)


class AdvancedStep1View(discord.ui.View):
    def __init__(self, step1: dict):
        super().__init__(timeout=120); self._step1 = step1

    @discord.ui.button(label="Rechercher", style=discord.ButtonStyle.primary, custom_id="adv_search_now")
    async def search_now(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        s = self._step1
        payload, labels = _parse_advanced_payload(
            s.get("prenom",""), s.get("nom",""), s.get("ville",""), s.get("annee",""), s.get("email",""),
            "", "", "", "", "",
        )
        if not labels and len(payload) <= 1:
            await interaction.followup.send(content="Remplis au moins un champ.", ephemeral=True); return
        prenom_v = payload.get("prenom",""); nom_v = payload.get("nom_famille","")
        if is_hidden(prenom_v, nom_v):
            await interaction.followup.send(content=build_no_result_text("  /  ".join(labels)), ephemeral=True); return
        label = "  /  ".join(labels) or "Recherche avancee"
        slug  = re.sub(r"[^a-z0-9]", "_", label.lower())[:40]
        await do_lookup(interaction, payload, label, slug)

    @discord.ui.button(label="Continuer >", style=discord.ButtonStyle.secondary, custom_id="adv_step2")
    async def step2(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AdvancedModal2(self._step1))


class AdvancedModal1(discord.ui.Modal, title="MAKK - Avance (1/2)"):
    f_prenom = discord.ui.TextInput(label="Prenom", placeholder="Jean", required=False, max_length=60)
    f_nom    = discord.ui.TextInput(label="Nom de famille", placeholder="Dupont", required=False, max_length=60)
    f_ville  = discord.ui.TextInput(label="Ville", placeholder="Paris", required=False, max_length=80)
    f_annee  = discord.ui.TextInput(label="Annee de naissance (ou JJ/MM/AAAA)", placeholder="1985  ou  14/07/1985", required=False, max_length=12)
    f_email  = discord.ui.TextInput(label="Email", placeholder="jean.dupont@gmail.com", required=False, max_length=120)

    async def on_submit(self, interaction: discord.Interaction):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
        step1 = {
            "prenom": self.f_prenom.value, "nom": self.f_nom.value,
            "ville":  self.f_ville.value,  "annee": self.f_annee.value,
            "email":  self.f_email.value,
        }
        filled = [f"**{k.capitalize()}** : {v}" for k, v in step1.items() if v.strip()]
        desc   = "\n".join(filled) if filled else "*(aucun critere)*"
        embed  = discord.Embed(
            title="Recherche avancee — etape 1 / 2",
            description=desc + "\n\n> Rechercher pour lancer / Continuer > pour ajouter tel, adresse, IDs...",
            color=GOLD,
        )
        await interaction.response.send_message(embed=embed, view=AdvancedStep1View(step1), ephemeral=True)

# ─── PanelView ────────────────────────────────────────────────────────────────

class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Recherche rapide",
        emoji=discord.PartialEmoji.from_str(EMOJI_LOOKUP),
        style=discord.ButtonStyle.secondary,
        custom_id="panel_quick",
    )
    async def quick(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
        await interaction.response.send_modal(QuickSearchModal())

    @discord.ui.button(
        label="Recherche AI",
        emoji=discord.PartialEmoji.from_str(EMOJI_AI),
        style=discord.ButtonStyle.secondary,
        custom_id="panel_ai",
    )
    async def ai_search(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
        await interaction.response.send_modal(AISearchModal())

    @discord.ui.button(
        label="Recherche avancee",
        emoji=discord.PartialEmoji.from_str(EMOJI_AVANCEE),
        style=discord.ButtonStyle.secondary,
        custom_id="panel_advanced",
    )
    async def advanced(self, interaction: discord.Interaction, button: discord.ui.Button):
        if is_blocked(interaction.user.id):
            await interaction.response.send_message(content="Acces refuse.", ephemeral=True); return
        await interaction.response.send_modal(AdvancedModal1())

# ─── Slash commands ───────────────────────────────────────────────────────────

@bot.tree.command(name="panel", description="Deploie le panel Makk Lookup dans ce salon")
async def panel(interaction: discord.Interaction):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    latency_ms = round(interaction.client.latency * 1000)
    await interaction.response.send_message(embed=build_panel_embed(latency_ms), view=PanelView())

@bot.tree.command(name="hide", description="[ADMIN] Cache une personne + associes")
@app_commands.describe(prenom="Prenom", nom="Nom")
async def hide(interaction: discord.Interaction, prenom: str, nom: str):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    await interaction.response.defer(ephemeral=True, thinking=True)
    count = await hide_with_associates(prenom, nom)
    await interaction.followup.send(
        embed=discord.Embed(title="Nom(s) cache(s)", description=f"`{prenom.upper()} {nom.upper()}` masque + **{count-1}** associe(s).", color=GOLD),
        ephemeral=True)

@bot.tree.command(name="unhide", description="[ADMIN] Revele un nom cache")
@app_commands.describe(prenom="Prenom", nom="Nom")
async def unhide(interaction: discord.Interaction, prenom: str, nom: str):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    hidden_names.discard((prenom.strip().lower(), nom.strip().lower()))
    await interaction.response.send_message(
        embed=discord.Embed(title="Nom revele", description=f"`{prenom.upper()} {nom.upper()}` consultable.", color=GREEN), ephemeral=True)

@bot.tree.command(name="hidelist", description="[ADMIN] Liste des noms caches")
async def hidelist(interaction: discord.Interaction):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    desc = ("```\n" + "\n".join(f"{p.upper()} {n.upper()}" for p, n in sorted(hidden_names)) + "\n```") if hidden_names else "Aucun nom cache."
    await interaction.response.send_message(
        embed=discord.Embed(title=f"Noms caches ({len(hidden_names)})", description=desc, color=GOLD), ephemeral=True)

@bot.tree.command(name="block", description="[ADMIN] Bloque un utilisateur")
@app_commands.describe(utilisateur="Utilisateur a bloquer")
async def block(interaction: discord.Interaction, utilisateur: discord.Member):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    blocked_users.add(utilisateur.id)
    await interaction.response.send_message(
        embed=discord.Embed(title="Utilisateur bloque", description=f"`{utilisateur}` bloque.", color=RED), ephemeral=True)

@bot.tree.command(name="unblock", description="[ADMIN] Debloque un utilisateur")
@app_commands.describe(utilisateur="Utilisateur a debloquer")
async def unblock(interaction: discord.Interaction, utilisateur: discord.Member):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    blocked_users.discard(utilisateur.id)
    await interaction.response.send_message(
        embed=discord.Embed(title="Utilisateur debloque", description=f"`{utilisateur}` debloque.", color=GREEN), ephemeral=True)

@bot.tree.command(name="blocklist", description="[ADMIN] Liste des utilisateurs bloques")
async def blocklist(interaction: discord.Interaction):
    if not is_admin(interaction.user.id):
        await interaction.response.send_message(content="Reserve aux admins.", ephemeral=True); return
    desc = ("```\n" + "\n".join(str(uid) for uid in blocked_users) + "\n```") if blocked_users else "Aucun utilisateur bloque."
    await interaction.response.send_message(
        embed=discord.Embed(title=f"Bloques ({len(blocked_users)})", description=desc, color=GOLD), ephemeral=True)

@bot.tree.command(name="ping", description="Latence du bot")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=discord.Embed(title="MAKK LOOKUP - Statut", description=f"```\nLatence : {round(bot.latency * 1000)} ms\n```", color=GOLD),
        ephemeral=True)

# ─── Events ───────────────────────────────────────────────────────────────────

@bot.event
async def on_ready():
    bot.add_view(PanelView())
    logger.info(f"Connecte : {bot.user} (id={bot.user.id})")
    try:
        synced = await bot.tree.sync()
        logger.info(f"{len(synced)} commande(s) synchronisee(s)")
    except Exception as e:
        logger.error(f"Sync echouee : {e}")
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name="MAKK LOOKUP"))

if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)

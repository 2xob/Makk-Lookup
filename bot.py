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
    """Construit le texte brut d'une fiche pour le bouton Copier."""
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
    """Construit le texte brut de tous les membres famille pour le bouton Copier."""
    parts = []
    for r in membres:
        prenom = r.get("prenom", "—")
        nom    = r.get("nom_famille", "—")
        lines  = [f"# {prenom} {nom}"]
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
        lines.append(f"  ┌─ {prenom} {nom}  ({i}/{total})  {'─' * 20}")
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
            "Sur chaque résultat, le bouton **Approfondir** trouve toute la famille :\n"
            "même email · même tél/mobile · même adresse · même nom de famille\n"
            "Export .txt + Copier disponibles sur chaque résultat et famille."
        ),
        inline=False,
    )
    embed.add_field(name="\u200b", value=f"-# 14 000 000 000 documents · {FOOTER_CREDIT}", inline=False)
    embed.set_image(url=BANNER)
    return embed


PER_PAGE = 1  # une fiche par page


def build_fiche_embed(r: dict, idx: int, total: int, took) -> discord.Embed:
    """
    Format image de référence :
    bloc code  # SOURCE / → Champ: valeur
    footer : Résultat X/Y · Xms · Aujourd'hui à HH:MM
    """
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
    """Retourne l'embed de la fiche à la page courante (1 fiche = 1 page)."""
    total = meta.get("total", len(results))
    took  = meta.get("took_ms", "?")
    return build_fiche_embed(results[page], page + 1, total, took)


FAM_PER_PAGE = 10  # 10 membres par page (au lieu de 5)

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
        lines    = build_fiche_lines(r)
        embed.add_field(
            name=f"👤  {prenom_f} {nom_f}  ({i}/{total})",
            value="\n".join(lines) if lines else "—",
            inline=False,
        )
    embed.set_footer(text=f"MAKK LOOKUP · {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    return embed


# ─── Logique famille ──────────────────────────────────────────────────────────

def is_likely_family(candidate: dict, fiche: dict) -> bool:
    """
    Règles famille :
    - Même email                              → famille
    - Même tél ou mobile (croisé)             → famille
    - Même adresse exacte + même ville        → famille (peu importe le nom)
    - Même nom de famille + même ville        → famille (lien de résidence)
    - Même nom de famille + même email ou tél → famille (sans ville)
    """
    nom_c   = (candidate.get("nom_famille") or "").lower()
    nom_f   = (fiche.get("nom_famille") or "").lower()
    ville_c = (candidate.get("ville") or "").lower()
    ville_f = (fiche.get("ville") or "").lower()

    same_email = bool(
        fiche.get("email") and candidate.get("email") and
        fiche["email"].lower() == candidate["email"].lower()
    )
    # Croisement tél/mobile dans les deux sens
    fiche_nums = {v for k in ("telephone", "mobile") if (v := fiche.get(k))}
    cand_nums  = {v for k in ("telephone", "mobile") if (v := candidate.get(k))}
    same_phone = bool(fiche_nums & cand_nums)

    same_adresse = bool(
        fiche.get("adresse") and candidate.get("adresse") and
        fiche["adresse"].lower() == candidate["adresse"].lower() and
        ville_f and ville_c and ville_f == ville_c
    )
    same_nom     = bool(nom_f and nom_c and nom_f == nom_c)
    same_ville   = bool(ville_f and ville_c and ville_f == ville_c)

    if same_email or same_phone or same_adresse:
        return True
    # Même nom + même ville → famille de résidence
    if same_nom and same_ville:
        return True
    # Même nom + email ou tél en commun (pas besoin de ville)
    if same_nom and (same_email or same_phone):
        return True
    return False


async def collect_famille(fiche: dict) -> list[dict]:
    """Collecte tous les membres de la famille d'une fiche."""
    nom_f    = fiche.get("nom_famille", "").lower()
    prenom_f = fiche.get("prenom", "").lower()
    candidats: dict[str, dict] = {}

    def add(r: dict):
        p = r.get("prenom", "").lower()
        n = r.get("nom_famille", "").lower()
        key = f"{p}|{n}"
        if key and key != f"{prenom_f}|{nom_f}" and key not in candidats:
            candidats[key] = r

    tasks = []

    # 1. Même email
    if fiche.get("email"):
        tasks.append(("reverse_email", fiche["email"]))
    # 2. Même téléphone / mobile
    for field in ("telephone", "mobile"):
        if fiche.get(field):
            tasks.append(("reverse_phone", fiche[field]))
    # 3. Même adresse exacte + ville
    if fiche.get("adresse") and fiche.get("ville"):
        tasks.append(("search_adresse", fiche))
    # 4. Même nom + même ville
    if fiche.get("nom_famille") and fiche.get("ville"):
        tasks.append(("search_nom_ville", fiche))
    # 5. Même nom sans ville (secours)
    if fiche.get("nom_famille"):
        tasks.append(("search_nom", fiche))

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
            elif kind == "search_nom_ville":
                f = t[1]
                d = await api_search({"nom_famille": f["nom_famille"], "ville": f["ville"], "flexible": False})
                return d.get("data", {}).get("results", [])
            elif kind == "search_nom":
                f = t[1]
                d = await api_search({"nom_famille": f["nom_famille"], "flexible": False})
                return d.get("data", {}).get("results", [])
        except Exception:
            return []

    results_list = await asyncio.gather(*[run_task(t) for t in tasks])
    for results in results_list:
        for r in results:
            add(r)

    return [r for r in candidats.values() if is_likely_family(r, fiche)]


# ─── hide étendu ─────────────────────────────────────────────────────────────

async def hide_with_associates(prenom: str, nom: str) -> int:
    """Cache la personne + toutes celles associées (même email, tél, adresse)."""
    key = (prenom.strip().lower(), nom.strip().lower())
    hidden_names.add(key)
    count = 1

    try:
        data = await api_search({"prenom": prenom, "nom_famille": nom, "flexible": False})
        results = data.get("data", {}).get("results", [])
        if not results:
            return count
        fiche = results[0]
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
        txt = membres_to_copy_text(self.membres)
        # Discord ne peut pas copier dans le presse-papier côté serveur,
        # on envoie le texte brut dans un bloc de code éphémère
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
        for i, r in enumerate(results[:25]):  # max 25 options Discord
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
        await interaction.followup.send(content="❌ Aucun membre de la famille trouvé.", ephemeral=True)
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
        self.n_pages     = len(results)   # 1 fiche = 1 page
        self._sync_buttons()

    def _sync_buttons(self):
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= self.n_pages - 1

    @discord.ui.button(emoji="⬅️", style=discord.ButtonStyle.secondary, custom_id="rv_prev")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_page_embed(self.results, self.meta, self.page),
            view=self,
        )

    @discord.ui.button(emoji="➡️", style=discord.ButtonStyle.secondary, custom_id="rv_next")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        self._sync_buttons()
        await interaction.response.edit_message(
            embed=build_page_embed(self.results, self.meta, self.page),
            view=self,
        )

    @discord.ui.button(label="Approfondir", style=discord.ButtonStyle.primary, emoji="🔎", custom_id="rv_approf")
    async def approfondir(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Approfondit la fiche actuellement affichée
        fiche = self.results[self.page]
        if len(self.results) == 1:
            await interaction.response.defer(ephemeral=True, thinking=True)
            await run_approfondir(interaction, fiche)
        else:
            view = FicheSelectView(self.results)
            await interaction.response.send_message(
                content="**Quelle fiche voulez-vous approfondir ?**",
                view=view,
                ephemeral=True,
            )

    @discord.ui.button(label="Exporter .txt", style=discord.ButtonStyle.secondary, emoji="📄", custom_id="rv_export")
    async def export(self, interaction: discord.Interaction, button: discord.ui.Button):
        file = discord.File(fp=io.BytesIO(self.txt_content.encode("utf-8")), filename=self.filename)
        await interaction.response.send_message(file=file, ephemeral=True)

    @discord.ui.button(label="Copier tout", style=discord.ButtonStyle.secondary, emoji="📋", custom_id="rv_copy")
    async def copy(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Copie TOUTES les fiches (pas seulement la page courante)
        parts = [fiche_to_copy_text(r) for r in self.results]
        txt   = "\n\n" + ("─" * 40) + "\n\n".join(parts)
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


# ─── Recherche avancée — helper payload ──────────────────────────────────────

def _parse_advanced_payload(
    prenom: str, nom: str, ville: str, annee: str, email: str,
    telephone: str, adresse: str, cp: str, ids_raw: str, societe: str,
) -> tuple[dict, list[str]]:
    """
    Construit le payload API et la liste de labels à partir des champs
    individuels des deux modals avancés. Aucun parsing d'ordre — chaque
    valeur est directement mappée à son champ API.
    """
    payload: dict = {"flexible": True}
    labels: list[str] = []

    # Identité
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

    # Contact
    if email := email.strip():
        if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            payload["email"] = email
            labels.append(email)
    if telephone := telephone.strip():
        num = telephone.replace(" ", "").replace("-", "").replace(".", "")
        if re.match(r"^(\+33|0033|0)[0-9]{8,9}$", num):
            payload["telephone"] = num
            labels.append(num)

    # Adresse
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

    # IDs (NIR, IBAN, SIRET, SIREN, Plaque, Discord)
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

    # Pro
    if societe := societe.strip():
        payload["societe"] = societe
        labels.append(societe)

    return payload, labels


# ─── Modal avancé — étape 2 (tél / adresse / CP / IDs / société) ─────────────

class AdvancedModal2(discord.ui.Modal, title="MAKK — Avancé (2/2)"):
    """Second modal : complète les critères optionnels."""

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
        # step1 contient les valeurs saisies dans le premier modal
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


# ─── Vue intermédiaire entre étape 1 et étape 2 ──────────────────────────────

class AdvancedStep1View(discord.ui.View):
    """
    Affichée après le premier modal. Deux boutons :
    • Rechercher maintenant (avec les 5 champs de l'étape 1)
    • Continuer → (ouvre l'étape 2 pour ajouter tél/adresse/IDs/société)
    """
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


# ─── Modal avancé — étape 1 (prénom / nom / ville / année / email) ────────────

class AdvancedModal1(discord.ui.Modal, title="MAKK — Avancé (1/2)"):
    """Premier modal : les 5 critères les plus courants, un par champ."""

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

        # Affiche un résumé + les deux boutons (Rechercher / Continuer)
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

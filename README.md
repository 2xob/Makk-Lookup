# Discord Bot — Brix API

Bot Discord qui expose la commande slash `/recherche` pour interroger l'API Brix.

## Commandes

| Commande | Description |
|---|---|
| `/recherche nom prenom [ville] [flexible]` | Recherche une personne |
| `/ping` | Vérifie la latence du bot |

## Stack

- Python 3.11.9
- [discord.py 2.4](https://discordpy.readthedocs.io/)
- [aiohttp](https://docs.aiohttp.org/) pour les appels API
- Hébergé sur [Railway](https://railway.app)

---

## Déploiement local

```bash
# 1. Clone le repo
git clone https://github.com/<toi>/<repo>.git
cd <repo>

# 2. Crée le virtualenv
python3.11 -m venv .venv
source .venv/bin/activate   # Windows : .venv\Scripts\activate

# 3. Installe les dépendances
pip install -r requirements.txt

# 4. Configure les secrets
cp .env.example .env
# Édite .env avec tes valeurs

# 5. Lance le bot
python bot.py
```

## Déploiement Railway

1. Push le code sur GitHub
2. Sur [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
3. Dans **Variables** ajoute :
   - `DISCORD_TOKEN` = ton token Discord
   - `BRIX_API_KEY` = ta clé API Brix (`brix_...`)
   - `BRIX_API_URL` = URL de base de l'API (ex : `https://api.brix.io`)
4. Railway détecte automatiquement `runtime.txt` et `Procfile` → deploy 🚀

## Création du bot Discord

1. Va sur [discord.com/developers/applications](https://discord.com/developers/applications)
2. **New Application** → nom → **Bot** → **Add Bot**
3. Active **"Message Content Intent"** dans Privileged Gateway Intents
4. Copie le **Token** → `DISCORD_TOKEN`
5. **OAuth2 → URL Generator** : coche `bot` + `applications.commands`
6. Permissions : `Send Messages`, `Embed Links`, `Use Slash Commands`
7. Colle l'URL générée dans ton navigateur pour inviter le bot

## Structure du projet

```
.
├── bot.py            # Code principal
├── requirements.txt  # Dépendances Python
├── runtime.txt       # Version Python pour Railway
├── Procfile          # Commande de démarrage
├── railway.toml      # Config Railway
├── .env.example      # Template des variables d'environnement
└── .gitignore
```

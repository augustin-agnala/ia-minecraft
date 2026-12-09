# ia-minecraft

Prototype d'agent Minecraft à deux étages : un « cerveau » Python asyncio qui décide, des « corps » mineflayer en Node.js qui perçoivent et agissent, reliés par un protocole JSON sur WebSocket.

![Python](https://img.shields.io/badge/Python-asyncio-3776AB?logo=python&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-mineflayer-339933?logo=nodedotjs&logoColor=white)
![WebSocket](https://img.shields.io/badge/protocole-WebSocket%20JSON-475569)
![Statut](https://img.shields.io/badge/statut-prototype-F59E0B)

![Architecture cerveau et corps](docs/diagrams/architecture.svg)

> **English summary.** Early prototype of a Minecraft agent with a brain/body split: a Python asyncio WebSocket server registers any number of Node.js mineflayer bots, receives their events (spawn, chat, health, death, position) and sends them commands (chat, path-finding, join a player, report position), broadcast or targeted, with automatic reconnection on both sides. Tested in June 2026 with two bots on a local 1.20.4 server; the brain is driven from a console, with no autonomous decision logic or language model yet.

## Vue d'ensemble

Projet personnel, prototype de juin 2026. Les bibliothèques de bots Minecraft sont surtout en JavaScript (mineflayer), l'écosystème IA en Python. Décision : un corps Node.js minimal qui perçoit et exécute, un cerveau Python qui centralise les décisions et pilote plusieurs corps. Le corps est remplaçable ; un planificateur ou un modèle de langage viendrait côté cerveau, sans toucher aux bots.

## Fonctionnalités

- Enregistrement des bots par nom, flux d'événements et de commandes, diffusion ou ciblage d'un bot.
- Reconnexion automatique des deux côtés.
- Déplacement par pathfinding, ralliement d'un joueur, position à la demande.
- Acquittement automatique des téléportations (`teleport_confirm`) : sans lui, le serveur renvoie le bot.
- Secret partagé facultatif entre cerveau et corps, écoute par défaut sur `127.0.0.1`, fonctionnement sans console (service).

## Architecture

![Protocole](docs/diagrams/protocole.svg)

**Corps (`bot/bot.js`).** Un processus par bot. Connexion au serveur Minecraft avec mineflayer et au cerveau par WebSocket, envoi de `hello` avec son nom (et le secret s'il est configuré), puis relais des événements du jeu. Commandes exécutées : `chat`, `goto` (pathfinding vers x, z avec mineflayer-pathfinder), `come` (rejoindre un joueur à 2 blocs près), `where`. Une commande dont le champ `target` désigne un autre bot est ignorée. Le `teleport_confirm` est envoyé à chaque paquet de position. Reconnexion : 3 s vers le cerveau, 5 s vers le serveur Minecraft.

**Cerveau (`cerveau/brain.py`).** Serveur `websockets` sur la boucle asyncio. Il tient la table des bots connectés, journalise les événements (santé seulement si elle baisse), salue un bot à son apparition et transmet les ordres de la console à tous les bots ou à un seul (`goto@Bot2 100 -40`). La console lit l'entrée standard dans un thread (`run_in_executor`) pour ne pas bloquer la boucle ; sans terminal, le serveur continue seul. Configuration par variables d'environnement.

## Stack

| Rôle | Outils |
|---|---|
| Cerveau | Python 3, asyncio, websockets |
| Corps | Node.js, mineflayer 4, mineflayer-pathfinder, ws |
| Test | Serveur Minecraft Java 1.20.4, mode hors ligne |

## Démarrage rapide

Prérequis : Python 3.10 ou plus, Node.js 18 ou plus, un serveur Minecraft Java 1.20.4 en `online-mode=false` (comptes hors ligne, donc réservé à un serveur local).

```bash
# Cerveau
cd cerveau
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
BRAIN_TOKEN=changeme python brain.py

# Un corps par terminal
cd bot && npm install
BRAIN_TOKEN=changeme BOT_NAME=AndyBot node bot.js
BRAIN_TOKEN=changeme BOT_NAME=AndyBot2 node bot.js
```

Console du cerveau : `bots`, `say Bonjour`, `come <pseudo>`, `goto@AndyBot 100 -40`, `where`.

## Structure du dépôt

```
.
├── cerveau/
│   ├── brain.py            serveur WebSocket, console de commande
│   └── requirements.txt
├── bot/
│   ├── bot.js              corps mineflayer
│   ├── package.json
│   └── package-lock.json
├── .env.example            variables du cerveau et du corps
└── docs/diagrams/          sources Graphviz et SVG
```

## État du projet

- Prototype, sans évolution depuis mi-juin 2026.
- Testé en juin 2026 avec deux bots simultanés sur un serveur vanilla 1.20.4 local en mode hors ligne.
- Aucune logique de décision autonome : le cerveau traite les événements, un opérateur donne les ordres à la console. Pas de modèle de langage, de planification, de mémoire, d'inventaire ni de récolte.
- Ajouts propres à ce dépôt : configuration par variables d'environnement, écoute sur `127.0.0.1`, secret partagé, fonctionnement en service ; serveur Minecraft et mondes retirés.
- Cerveau vérifié avec un faux corps Python : bot au secret invalide refusé (code 4401), bot valide enregistré et salué à son apparition. Corps non relancé contre un serveur Minecraft depuis juin 2026.

## Mon rôle

- Projet personnel, mené seul : architecture cerveau et corps, protocole JSON, les deux programmes.
- Serveur de test et essais à deux bots.

## Licence

MIT, voir [LICENSE](LICENSE).

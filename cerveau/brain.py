"""Cerveau : serveur WebSocket qui reçoit les événements des bots et leur envoie des commandes.

Configuration par variables d'environnement :
  BRAIN_HOST   adresse d'écoute (défaut 127.0.0.1)
  BRAIN_PORT   port d'écoute (défaut 8765)
  BRAIN_TOKEN  secret partagé facultatif ; s'il est défini, un bot qui ne le
               présente pas dans son message « hello » est déconnecté
"""
import asyncio
import hmac
import json
import os

import websockets

BRAIN_HOST = os.environ.get("BRAIN_HOST", "127.0.0.1")
BRAIN_PORT = int(os.environ.get("BRAIN_PORT", "8765"))
BRAIN_TOKEN = os.environ.get("BRAIN_TOKEN", "")

# bots connectés, par nom : {nom_bot: websocket}
clients = {}


def token_ok(evt: dict) -> bool:
    """Vrai si aucun secret n'est exigé, ou si le bot présente le bon."""
    if not BRAIN_TOKEN:
        return True
    return hmac.compare_digest(str(evt.get("token", "")), BRAIN_TOKEN)

async def broadcast(cmd: dict, target: str | None = None):
    """Envoie une commande à tous les bots, ou à un seul si target est précisé."""
    if not clients:
        print("[cerveau] aucun bot connecté")
        return
    if target:
        if target not in clients:
            print(f"[cerveau] bot '{target}' inconnu. Bots connectés: {list(clients)}")
            return
        cmd = {**cmd, "target": target}
        await clients[target].send(json.dumps(cmd))
    else:
        msg = json.dumps(cmd)
        await asyncio.gather(*(ws.send(msg) for ws in clients.values()))

async def handle_bot(ws):
    """Enregistre un bot et écoute ses événements."""
    bot_name = None
    try:
        async for raw in ws:
            evt = json.loads(raw)
            kind = evt.get("event")
            name = evt.get("bot", "?")

            if bot_name is None and kind != "hello":
                # Tant qu'un bot ne s'est pas présenté, on ignore ses messages.
                continue

            if kind == "hello":
                if not token_ok(evt):
                    print("[cerveau] bot refusé : secret absent ou invalide")
                    await ws.close(code=4401, reason="unauthorized")
                    return
                bot_name = evt.get("name")
                clients[bot_name] = ws
                print(f"[cerveau] bot '{bot_name}' enregistré (total: {len(clients)})")
            elif kind == "spawn":
                print(f"[event] {name} est apparu dans le monde")
                await ws.send(json.dumps({"cmd": "chat", "text": "Bonjour ! Je suis pret."}))
            elif kind == "chat":
                print(f"[{name}] chat <{evt['username']}> {evt['message']}")
            elif kind == "goto_done":
                print(f"[{name}] arrivé en ({evt['x']}, {evt['z']})")
            elif kind == "come_done":
                print(f"[{name}] a rejoint {evt['username']}")
            elif kind == "where":
                print(f"[{name}] position: ({evt['x']:.1f}, {evt['y']:.1f}, {evt['z']:.1f})")
            elif kind == "health":
                # Limite le bruit: n'affiche que si santé basse
                if evt['health'] < 18 or evt['food'] < 18:
                    print(f"[{name}] santé: {evt['health']:.1f}/20, faim: {evt['food']}/20")
            elif kind == "death":
                print(f"[{name}] est mort")
            elif kind == "kicked":
                print(f"[{name}] kické: {evt['reason']}")
            elif kind == "disconnected":
                print(f"[{name}] déconnecté: {evt['reason']}")
            elif kind == "error":
                print(f"[{name}] ERREUR: {evt['detail']}")
            else:
                print(f"[{name}] event inconnu: {evt}")
    except websockets.exceptions.ConnectionClosed:
        pass
    except Exception as e:
        print(f"[cerveau] erreur dans handle_bot: {e}")
    finally:
        if bot_name and bot_name in clients:
            del clients[bot_name]
            print(f"[cerveau] bot '{bot_name}' déconnecté (reste: {len(clients)})")

def print_help():
    print("""
Commandes disponibles:
  bots                       → liste des bots connectés
  say <texte>                → tous les bots disent <texte>
  say@<bot> <texte>          → seul <bot> dit <texte>
  goto <x> <z>               → tous vont en (x,z)
  goto@<bot> <x> <z>         → seul <bot> y va
  come <pseudo>              → tous rejoignent le joueur <pseudo>
  come@<bot> <pseudo>        → seul <bot> rejoint
  where                      → tous renvoient leur position
  where@<bot>                → seul <bot> renvoie
  help                       → ce message
  quit                       → arrêt
""")

async def console():
    """Lit les commandes au clavier. Sans terminal (service), le serveur continue seul."""
    loop = asyncio.get_running_loop()
    print_help()
    while True:
        try:
            line = (await loop.run_in_executor(None, input, "> ")).strip()
        except EOFError:
            print("[cerveau] pas d'entrée standard : fonctionnement sans console")
            await asyncio.Future()  # attend indéfiniment
        if not line:
            continue
        if line == "quit":
            break
        if line == "help":
            print_help()
            continue
        if line == "bots":
            print(f"Bots connectés: {list(clients) or '(aucun)'}")
            continue

        # Parsing : commande@bot ou juste commande
        parts = line.split()
        head = parts[0]
        if "@" in head:
            verb, target = head.split("@", 1)
        else:
            verb, target = head, None

        try:
            if verb == "say":
                text = " ".join(parts[1:])
                await broadcast({"cmd": "chat", "text": text}, target)
            elif verb == "goto" and len(parts) == 3:
                await broadcast({"cmd": "goto", "x": int(parts[1]), "z": int(parts[2])}, target)
            elif verb == "come" and len(parts) == 2:
                await broadcast({"cmd": "come", "username": parts[1]}, target)
            elif verb == "where":
                await broadcast({"cmd": "where"}, target)
            else:
                print("commande non reconnue. Tape 'help'.")
        except Exception as e:
            print(f"[cerveau] erreur: {e}")

async def main():
    async with websockets.serve(handle_bot, BRAIN_HOST, BRAIN_PORT):
        print(f"[cerveau] serveur WebSocket sur ws://{BRAIN_HOST}:{BRAIN_PORT}"
              f" (secret {'exigé' if BRAIN_TOKEN else 'non exigé'})")
        await console()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[cerveau] arrêt propre.")
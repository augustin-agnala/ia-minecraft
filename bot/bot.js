const mineflayer = require('mineflayer')
const { pathfinder, Movements, goals } = require('mineflayer-pathfinder')
const WebSocket = require('ws')

// ---------- Configuration ----------
const MC_HOST    = process.env.MC_HOST    || 'localhost'
const MC_PORT    = parseInt(process.env.MC_PORT || '25565', 10)
const MC_VERSION = process.env.MC_VERSION || '1.20.4'
const BOT_NAME   = process.env.BOT_NAME   || 'AndyBot'
const BRAIN_URL  = process.env.BRAIN_URL  || 'ws://localhost:8765'
const BRAIN_TOKEN = process.env.BRAIN_TOKEN || ''  // secret partagé facultatif

// ---------- Connexion au cerveau Python (avec auto-reconnect) ----------
let brain = null
function connectBrain () {
  brain = new WebSocket(BRAIN_URL)
  brain.on('open',    () => {
    console.log(`[${BOT_NAME}] connecté au cerveau Python`)
    // On envoie notre nom au cerveau dès la connexion, comme "hello"
    const hello = { event: 'hello', name: BOT_NAME }
    if (BRAIN_TOKEN) hello.token = BRAIN_TOKEN
    sendEvent(hello)
  })
  brain.on('message', (data) => handleCommand(JSON.parse(data.toString())))
  brain.on('close',   () => { console.log(`[${BOT_NAME}] cerveau déconnecté, retry 3s`); setTimeout(connectBrain, 3000) })
  brain.on('error',   (e) => console.log(`[${BOT_NAME}] erreur WS:`, e.message))
}
function sendEvent (obj) {
  if (brain && brain.readyState === WebSocket.OPEN) {
    brain.send(JSON.stringify({ ...obj, bot: BOT_NAME }))
  }
}

// ---------- Création du bot Minecraft (avec auto-reconnect) ----------
let bot = null

function createBot () {
  console.log(`[${BOT_NAME}] connexion au serveur Minecraft ${MC_HOST}:${MC_PORT}...`)
  bot = mineflayer.createBot({
    host: MC_HOST, port: MC_PORT, username: BOT_NAME,
    auth: 'offline', version: MC_VERSION
  })
  bot.loadPlugin(pathfinder)
  
  bot._client.on('position', (packet) => {
    if (!bot.entity) return
    bot.entity.position.set(packet.x, packet.y, packet.z)
    bot.entity.velocity.set(0, 0, 0)
    // CRUCIAL : acquittement de la téléportation pour éviter le kick
    if (packet.teleportId !== undefined) {
      try {
        bot._client.write('teleport_confirm', { teleportId: packet.teleportId })
      } catch (e) { /* ignore */ }
    }
  })

  bot.once('spawn', () => {
    setTimeout(() => {
      const defaultMove = new Movements(bot)
      bot.pathfinder.setMovements(defaultMove)
      console.log(`[${BOT_NAME}] apparu dans le monde (prêt)`)
      sendEvent({ event: 'spawn', name: BOT_NAME })
    }, 1000)
  })

  bot.on('chat', (username, message) => {
    if (username === bot.username) return
    sendEvent({ event: 'chat', username, message })
  })

  bot.on('health', () => {
    sendEvent({ event: 'health', health: bot.health, food: bot.food })
  })

  bot.on('death', () => {
    console.log(`[${BOT_NAME}] mort - respawn automatique`)
    sendEvent({ event: 'death' })
  })

  bot.on('kicked', (reason) => {
    console.log(`[${BOT_NAME}] kické:`, JSON.stringify(reason))
    sendEvent({ event: 'kicked', reason: JSON.stringify(reason) })
  })

  bot.on('end', (reason) => {
    console.log(`[${BOT_NAME}] déconnecté du serveur MC: ${reason} - retry 5s`)
    sendEvent({ event: 'disconnected', reason: String(reason) })
    setTimeout(createBot, 5000)
  })

  bot.on('error', (err) => {
    console.log(`[${BOT_NAME}] erreur:`, err.message)
  })
}

// ---------- Exécution des commandes venant du cerveau ----------
async function handleCommand (cmd) {
  // Filtrage: si la commande cible un bot précis et que ce n'est pas nous, on ignore
  if (cmd.target && cmd.target !== BOT_NAME) return

  if (!bot || !bot.entity) {
    sendEvent({ event: 'error', detail: 'bot non prêt' })
    return
  }
  try {
    if (cmd.cmd === 'chat') {
      bot.chat(cmd.text)
    } else if (cmd.cmd === 'goto') {
      await bot.pathfinder.goto(new goals.GoalXZ(cmd.x, cmd.z))
      sendEvent({ event: 'goto_done', x: cmd.x, z: cmd.z })
    } else if (cmd.cmd === 'come') {
      // Rejoindre un joueur par son pseudo
      const target = bot.players[cmd.username]?.entity
      if (!target) {
        sendEvent({ event: 'error', detail: `joueur ${cmd.username} introuvable` })
        return
      }
      await bot.pathfinder.goto(new goals.GoalNear(target.position.x, target.position.y, target.position.z, 2))
      sendEvent({ event: 'come_done', username: cmd.username })
    } else if (cmd.cmd === 'where') {
      // Renvoie sa position
      const p = bot.entity.position
      sendEvent({ event: 'where', x: p.x, y: p.y, z: p.z })
    } else {
      sendEvent({ event: 'error', detail: 'commande inconnue: ' + cmd.cmd })
    }
  } catch (e) {
    sendEvent({ event: 'error', detail: e.message })
  }
}

// ---------- Filet de sécurité global ----------
process.on('uncaughtException', (err) => {
  console.log(`[${BOT_NAME}] uncaughtException:`, err.message)
})
process.on('unhandledRejection', (err) => {
  console.log(`[${BOT_NAME}] unhandledRejection:`, err?.message || err)
})

connectBrain()
createBot()
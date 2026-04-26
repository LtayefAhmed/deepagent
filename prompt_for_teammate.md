# PROMPT POUR CURSOR – Copie TOUT de ---START--- à ---END---

## ---START---

# MISSION : Intégrer le système multi-agent Sandy Lab dans ce projet

## Contexte
Ce projet est pour le hackathon **Code It Up 6.0** (thème SpongeBob). Le frontend et le backend sont déjà construits. Un coéquipier a développé un **système multi-agent fonctionnel** en Python utilisant le framework `deepagents` (basé sur LangGraph) avec des modèles gratuits OpenRouter. Ce système a été téléchargé depuis GitHub dans le dossier `deepagent/` de ce projet.

**Ta mission en 2 parties :**
1. **PARTIE 1** : Configurer et vérifier que le système d'agents fonctionne
2. **PARTIE 2** : Adapter le frontend et le backend existants pour qu'ils utilisent ce nouveau système d'agents (remplacer l'ancien système qui ne marchait pas)

---

## PARTIE 1 : Setup du Système d'Agents

### Étape 1 : Créer l'environnement virtuel Python et installer les dépendances

```bash
cd deepagent
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# Linux/Mac:
# source .venv/bin/activate

pip install deepagents langchain-openrouter tavily-python psycopg2-binary python-dotenv fastapi uvicorn
```

### Étape 2 : Configurer le fichier `.env`

Crée le fichier `deepagent/.env` avec :
```env
# ── OpenRouter Configuration ──
OPENROUTER_API_KEY=<DEMANDE LA CLÉ À L'UTILISATEUR - obtenue sur openrouter.ai/keys>
MODEL_NAME=nvidia/nemotron-3-super-120b-a12b:free

# ── Tavily (Web Search) ──
TAVILY_API_KEY=<DEMANDE LA CLÉ À L'UTILISATEUR - obtenue sur tavily.com>

# ── Database Configuration ──
DB_NAME=sandy_lab
DB_USER=sandy
DB_PASSWORD=sandy123
DB_HOST=localhost
DB_PORT=5433

# ── Mock Mode (true = données en mémoire, false = PostgreSQL réel) ──
USE_MOCK_DB=true
```

> **Important** : Demande à l'utilisateur ses clés API OpenRouter et Tavily. Le `USE_MOCK_DB=true` permet de tester sans avoir PostgreSQL installé grâce à des données SpongeBob en mémoire.

### Étape 3 : Vérifier que tous les fichiers du système d'agents existent

Le dossier `deepagent/` doit contenir ces fichiers (ils viennent du GitHub) :
```
deepagent/
├── .env                     # Clés API (créé à l'étape 2)
├── config.py                # Chargement centralisé de la config
├── agents.py                # Factory des agents (Planner + 3 sub-agents)
├── api.py                   # API REST FastAPI (l'interface avec le frontend)
├── run.py                   # Runner CLI interactif (pour tester en local)
├── monitoring.py            # Tracking de toutes les actions IA
├── test_tools.py            # Suite de tests (32 tests)
├── requirements.txt
├── tools/
│   ├── __init__.py
│   ├── db_tools.py          # Outils CRUD base de données (mock + live)
│   ├── research_tools.py    # Recherche web Tavily + cache
│   └── inventory_tools.py   # Analyse des stocks & alertes
└── readme.md                # Schéma de la base de données
```

**Vérifie que tous ces fichiers existent.** S'il en manque, lis les fichiers qui existent pour comprendre leur contenu et signale le problème.

### Étape 4 : Lancer les tests pour vérifier que tout fonctionne

```bash
cd deepagent
.\.venv\Scripts\python test_tools.py   # Windows
# ou: python test_tools.py si le venv est activé
```

**Résultat attendu** : `🎉 ALL 32 TESTS PASSED!`

Si des tests échouent, corrige les problèmes (imports manquants, fichiers manquants, etc.).

### Étape 5 : Tester le système d'agents avec l'API

```bash
# Démarrer l'API des agents :
cd deepagent
.\.venv\Scripts\python -m uvicorn api:app --reload --port 8000
```

Puis teste avec une requête :
```bash
curl -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d "{\"message\": \"What items are low in stock?\"}"
```

**Résultat attendu** : Une réponse JSON avec `session_id`, `response` contenant les articles en rupture de stock, et `pending_approval: false`.

Si tu obtiens une erreur `TooManyRequests` (rate limit), change le modèle dans `.env` :
```
MODEL_NAME=google/gemma-4-31b-it:free
# ou
MODEL_NAME=openai/gpt-oss-20b:free
# ou
MODEL_NAME=qwen/qwen3-coder:free
# ou
MODEL_NAME=meta-llama/llama-3.3-70b-instruct:free
```

---

## Architecture du Système d'Agents (pour comprendre comment l'intégrer)

```
Utilisateur → Frontend → Backend → Agent API (api.py :8000)
                                        ↓
                                 🧠 Planner Agent (Orchestrateur)
                                ↙        ↓          ↘
                          🔬 Research  📦 Inventory  🗄️ Database
                          (web search) (stocks)     (CRUD + approbation)
```

### Les 3 sub-agents :

1. **Research Agent** (🔬) : Recherche web via Tavily, cache les résultats
2. **Inventory Agent** (📦) : Analyse des stocks, alertes de rupture, besoins projets
3. **Database Agent** (🗄️) : CRUD avec **human-in-the-loop** (l'utilisateur DOIT approuver chaque écriture en base)

### Le flow d'approbation (CRITIQUE pour le hackathon) :

Quand l'utilisateur demande de MODIFIER la base de données (créer un projet, mettre à jour un stock, etc.) :
1. L'agent envoie une réponse avec `pending_approval: true` et `approval_details`
2. Le frontend affiche un dialogue de confirmation avec les détails de l'opération
3. L'utilisateur clique "Approuver" ou "Rejeter"
4. Le frontend envoie `POST /approve` avec `{session_id, approved: true/false}`
5. L'agent exécute (ou annule) l'opération et renvoie le résultat

---

## Les Endpoints de l'API des Agents (ce que le frontend/backend doit appeler)

L'API tourne sur `http://localhost:8000`

### `GET /health`
Retourne : `{"status": "ok", "service": "sandy-lab-agents"}`

### `POST /chat`
**Request :**
```json
{
  "message": "What items are low in stock?",
  "session_id": "optionnel-auto-généré-sinon"
}
```
**Response (normale) :**
```json
{
  "session_id": "abc123",
  "response": "🔴 CRITICAL: Acorn Fuel (3/10 barrels)...",
  "pending_approval": false,
  "approval_details": null
}
```
**Response (approbation requise) :**
```json
{
  "session_id": "abc123",
  "response": "⚠️ A database write operation requires your approval.",
  "pending_approval": true,
  "approval_details": {
    "tool_name": "create_project",
    "args": {"name": "Bubble Bot", "status": "planned"}
  }
}
```

### `POST /approve`
**Request :**
```json
{
  "session_id": "abc123",
  "approved": true
}
```
**Response :**
```json
{
  "status": "approved",
  "response": "Project 'Bubble Bot' has been created successfully!"
}
```

### `GET /monitoring`
**Response :**
```json
{
  "session_duration_seconds": 120.5,
  "total_actions": 15,
  "actions_by_agent": {"planner": 5, "research": 3, "inventory": 4, "database": 3},
  "actions_by_tool": {"web_search": 2, "check_stock_levels": 3},
  "token_usage": {"prompt_tokens": 1500, "completion_tokens": 800, "total_tokens": 2300},
  "pending_approvals": 0,
  "approval_stats": {"total_requests": 3, "approved": 2, "rejected": 1, "pending": 0}
}
```

### `GET /actions?limit=20`
**Response :**
```json
{
  "total": 15,
  "actions": [
    {
      "id": 1,
      "timestamp": "2026-04-26T10:30:00",
      "agent_name": "inventory",
      "action_type": "tool_call",
      "description": "Called check_stock_levels",
      "metadata": {"tool_name": "check_stock_levels", "arguments": {}},
      "status": "completed"
    }
  ]
}
```

---

## PARTIE 2 : Adapter le Frontend et Backend existants

Maintenant que le système d'agents fonctionne, tu dois adapter le projet existant pour l'utiliser.

### Étape 6 : Analyser le projet existant

Explore le projet complet (en dehors du dossier `deepagent/`) :
1. Identifie le framework frontend (React, Vue, Angular, etc.)
2. Identifie le framework backend (Express, FastAPI, Flask, Spring, etc.)
3. Trouve l'ancien système d'agents qui ne marchait pas
4. Identifie comment le frontend communique avec le backend (routes, fetch, axios, etc.)

### Étape 7 : Connecter le backend à l'API des agents

**Option A** – Si le backend est en Python (FastAPI/Flask) : Monte l'API des agents directement dans le backend :
```python
# Dans le fichier principal du backend :
from deepagent.api import app as agent_app
# Si FastAPI :
app.mount("/agent", agent_app)
# Les endpoints deviennent : /agent/chat, /agent/approve, /agent/monitoring
```

**Option B** – Si le backend est en Node.js/autre : Fais un proxy vers l'API des agents :
```javascript
// Exemple avec Express :
const axios = require('axios');
const AGENT_API = 'http://localhost:8000';

app.post('/api/chat', async (req, res) => {
  const response = await axios.post(`${AGENT_API}/chat`, req.body);
  res.json(response.data);
});

app.post('/api/approve', async (req, res) => {
  const response = await axios.post(`${AGENT_API}/approve`, req.body);
  res.json(response.data);
});

app.get('/api/monitoring', async (req, res) => {
  const response = await axios.get(`${AGENT_API}/monitoring`);
  res.json(response.data);
});

app.get('/api/actions', async (req, res) => {
  const response = await axios.get(`${AGENT_API}/actions`, { params: req.query });
  res.json(response.data);
});
```

**Option C** – Le frontend appelle directement l'API des agents (CORS est activé) :
```javascript
const AGENT_URL = 'http://localhost:8000';
// Direct fetch from frontend - works because CORS is enabled
```

### Étape 8 : Adapter le frontend pour le chat avec les agents

Trouve le composant de chat dans le frontend et modifie-le pour :

1. **Envoyer les messages** à `POST /chat` (ou via le proxy backend) :
```javascript
async function sendMessage(message) {
  const res = await fetch('/api/chat', {  // ou http://localhost:8000/chat
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, session_id: currentSessionId })
  });
  const data = await res.json();
  
  // Sauvegarder le session_id pour les prochains messages
  currentSessionId = data.session_id;
  
  if (data.pending_approval) {
    // Afficher le modal d'approbation
    showApprovalDialog(data.approval_details, data.session_id);
  } else {
    // Afficher la réponse dans le chat
    displayMessage(data.response);
  }
}
```

2. **Gérer le flow d'approbation** :
```javascript
async function handleApproval(sessionId, approved) {
  const res = await fetch('/api/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, approved })
  });
  const data = await res.json();
  displayMessage(data.response);
}
```

### Étape 9 : Adapter/créer le dashboard de monitoring

Connecte le dashboard existant (ou crées-en un) à :
- `GET /monitoring` pour les statistiques globales
- `GET /actions` pour le log des actions

### Étape 10 : Connecter la base de données

Si le projet utilise déjà PostgreSQL et Docker :
1. Mets `USE_MOCK_DB=false` dans `deepagent/.env`
2. Assure-toi que les ports DB correspondent (5433 pour Docker, 5432 pour local)
3. Lance `python setup_db.py` pour créer les tables

Si pas de DB disponible : garde `USE_MOCK_DB=true` pour la démo.

### Étape 11 : Script de lancement unifié

Crée un script pour tout lancer en même temps :

**Windows (`start.bat`):**
```bat
@echo off
echo Starting Agent API...
start /B cmd /c "cd deepagent && .\.venv\Scripts\python -m uvicorn api:app --port 8000"
timeout /t 3
echo Starting Backend...
rem AJOUTE ICI LA COMMANDE POUR LANCER TON BACKEND
echo Starting Frontend...
rem AJOUTE ICI LA COMMANDE POUR LANCER TON FRONTEND
echo.
echo All services started!
echo   Agent API: http://localhost:8000
echo   Backend:   http://localhost:XXXX
echo   Frontend:  http://localhost:XXXX
```

---

## Schéma de la Base de Données

Tables PostgreSQL dans la DB `sandy_lab` :

- **projects** : id, name, description, status (planned/ongoing/completed), priority, created_at
- **inventory** : id, name, category, quantity, unit, min_required, last_updated
- **project_requirements** : id, project_id→projects, inventory_id→inventory, required_quantity
- **experiments_log** : id, project_id→projects, result, success, notes, created_at
- **ai_actions_log** : id, action_type, description, metadata (JSONB), created_at
- **research_cache** : id, topic, summary, source, created_at
- **inventory_transactions** : id, inventory_id→inventory, change_amount, reason, created_at
- **agent_tasks** : id, task, status (pending/running/completed/failed), result, created_at

---

## Modèles OpenRouter gratuits avec Tool Calling (si rate limité, essaie un autre)

- `nvidia/nemotron-3-super-120b-a12b:free` ← recommandé
- `google/gemma-4-31b-it:free`
- `google/gemma-4-26b-a4b-it:free`
- `meta-llama/llama-3.3-70b-instruct:free`
- `openai/gpt-oss-20b:free`
- `openai/gpt-oss-120b:free`
- `qwen/qwen3-coder:free`
- `minimax/minimax-m2.5:free`

---

## Règles Importantes

1. **NE MODIFIE PAS** les fichiers dans `deepagent/` sauf le `.env`. Le système d'agents est terminé et testé.
2. Le flow d'approbation (human-in-the-loop) est **critique** pour le hackathon — l'AI Architecture vaut 30 points.
3. Chaque `POST /chat` doit envoyer le même `session_id` pour maintenir le contexte de la conversation.
4. En cas de rate limit, attends 30 secondes ou change de modèle dans `.env`.
5. Le système a un mode mock avec des données SpongeBob (projets: Underwater Rocket, Karate Glove Analyzer; inventaire: Oxygen Tanks, Acorn Fuel en rupture, etc.).

## ---END---

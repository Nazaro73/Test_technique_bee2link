# Test technique — Agent vocal de prise de rendez-vous

Deux composants :

- **`api.py`** — API Flask exposant `POST /end-of-call`, qui persiste un résumé d'appel dans SQLite (`calls.db`).
- **`agent.py`** — Agent vocal LiveKit qui demande la date de rendez-vous, raccroche quand le client dit au revoir et notifie l'API.

## Installation

```bash
python -m venv .venv
. .venv/Scripts/activate   # PowerShell : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env       # puis remplir les clés
```

## Lancement

Dans deux terminaux :

```bash
# 1. API
python api.py

# 2. Agent (mode développement LiveKit)
python agent.py dev
```

## `POST /end-of-call`

Body JSON (tous les champs optionnels) :

```json
{
  "room_name": "abc",
  "appointment_date": "le 12 juin à 10h",
  "ended_at": "2026-05-20T10:00:00Z"
}
```

Réponse : `201 {"id": <int>, "status": "ok"}`.

## Choix

- **SQLite + `sqlite3` stdlib** : zéro dépendance supplémentaire, suffisant pour la démo.
- **`function_tool`** côté agent : la décision d'enregistrer la date et de raccrocher est prise par le LLM, pas par du parsing manuel.
- **Notification via `add_shutdown_callback`** : garantit l'appel à `/end-of-call` quel que soit le motif de fin (raccroché par l'utilisateur, déconnexion, etc.).

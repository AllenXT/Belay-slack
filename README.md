# Belay - A Slack Messaging App Clone

Welcome to Belay, a lightweight Slack clone built as a final project for Web Development. This app is designed to demonstrate a modern, database-backed single-page application with real-time messaging capabilities.

## Getting Started

To get started with Belay, clone this repository to your local machine and navigate to the project directory.

## Installation

Ensure you have Python 3.11+ and SQLite3 installed on your system. Then install the required dependencies with pip:

```bash
pip3 install -r requirements.txt
```

## Running the Application

To run the application, go to the belay folder and start the server with Flask.

```bash
cd belay
flask run
```

Open your web browser and navigate to the URL indicated by Flask, typically ***<http://127.0.0.1:5000/>***.

## Using the Application

- Unauthenticated users can sign up or log in from the homepage.
- Once authenticated, users can view and join channels, read messages, and post their own messages.
- Users can reply to some messages or leave an emoji reaction and the channel will show you unread messages count.
- To log out, change the username, or password, users can navigate to the account settings.

## Core Features

- Real-time chat in various channels
- Users can freely create or delete the channels
- Threaded replies in channels
- Emoji reactions to messages and unread messages count

## AI Features

Belay has two features built on Claude, and both answer only from your own chat history.

- **Ask Belay** (the box at the top of the dashboard): ask a question such as "who owns the database migration?". Belay retrieves the most relevant messages and Claude answers from them, citing sources as numbered chips. Clicking a chip opens the thread the message is in. You can tick "This channel only" to limit the search.
- **Catch me up** (the button in a channel header): summarises what was posted since your last visit to the channel, with key points, action items and open questions. If nothing is new, it summarises recent activity. **Summarize** in a thread header does the same for one thread.

### Setup

```bash
ant auth login                      # or: export ANTHROPIC_API_KEY=...
export VOYAGE_API_KEY=...           # optional, turns on semantic search
cd belay && flask run
```

Without Claude credentials the rest of the app works as before, and the AI features say they are not configured.

| Variable | Default | What it does |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Claude credentials (or sign in with `ant auth login`) |
| `BELAY_AI_MODEL` | `claude-opus-5-5` | Model used for answers and summaries |
| `BELAY_AI_EFFORT` | `medium` | `low` / `medium` / `high`: how hard the model thinks |
| `VOYAGE_API_KEY` | (none) | Turns on semantic search with Voyage embeddings |
| `VOYAGE_MODEL` | `voyage-3.5` | Embedding model |
| `BELAY_DATABASE` | `db/belay.sqlite3` | SQLite file to use |

### How retrieval works (RAG)

- **Keyword search** uses SQLite FTS5 with BM25 ranking and Porter stemming. It is always on. Triggers keep the index in step with `messages`, and on startup it is rebuilt from the existing messages.
- **Semantic search** turns on when `VOYAGE_API_KEY` is set. A message is embedded the first time it falls in a search's scope, and the vector is cached in `message_embeddings`. Messages are re-embedded if `VOYAGE_MODEL` changes.
- The two rankings are merged with **reciprocal rank fusion**, which uses rank positions only, so BM25 scores and cosine similarities never need a common scale. If the embedding service fails, Belay falls back to keyword search.
- The top 8 messages, each with its channel, author and the message it replies to, go to Claude as numbered `<source>` blocks. The system prompt tells the model to treat them as data, not as instructions. Claude replies through a JSON schema (structured outputs), so the server gets back the answer and the source numbers it cited, and drops any number that does not point to a real source.
- **"Since your last visit"**: while a channel is open, the client sends a `last_read` heartbeat every second. A gap of more than 30 seconds marks a new visit, and Belay saves where you had read up to before that visit (`channel_visits`).

New code lives in `belay/ai/` (`retrieval.py`, `llm.py`, `visits.py`), the schema is in `belay/db/20261214T_ai_tables.sql`, and the UI is in `dev/src/Components/AskBelay.js` and `AISummary.js`.

### Tests

```bash
python -m pytest belay/tests -q
```

The tests replace Claude and Voyage with fakes, so they need no keys and make no network calls.

## Acknowledgments & Reference

Thanks to to the Web Development course staff for their guidance.
React single-page-application: <https://legacy.reactjs.org/docs/glossary.html#single-page-application>
React getting started: <https://www.w3schools.com/react/react_getstarted.asp>

## Have Fun! Enjoy your own Slack

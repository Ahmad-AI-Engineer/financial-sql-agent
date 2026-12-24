# Financial SQL Agent

A conversational agent that answers natural-language questions about a PostgreSQL financial database. Ask questions in plain English — the LangChain agent writes the SQL, runs it read-only, and returns a plain-language answer.

```
Browser → Streamlit → LangChain Agent → OpenRouter LLM
                              ↓ tool call
                         run_sql (read-only) → PostgreSQL
```

> **Try it:** "What is the total amount of unpaid invoices?" → agent writes `SELECT SUM(amount) FROM invoices WHERE paid = false` → returns the answer in plain English.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Agent | LangChain (tool-calling agent + `InMemorySaver` checkpointer) |
| LLM | Any OpenRouter tool-calling model (default: `nvidia/nemotron-3-ultra`) |
| Frontend | Streamlit chat interface |
| Database | PostgreSQL 16 (read-only connection enforced) |
| Deployment | Docker Compose (postgres → setup → app, ordered startup) |

---

## Quickstart

```bash
cp .env.example .env        # add your OPENROUTER_API_KEY
docker compose up --build   # starts postgres, seeds demo data, launches Streamlit
# open http://localhost:8502
```

---

## How it works

1. **Schema YAML** — `schema.yaml` tells the LLM which tables, columns, and joins exist (no dynamic introspection at query time)
2. **Tool-calling agent** — LangChain binds the `run_sql` tool to the LLM; the model decides when to call it
3. **SQL guard** — `run_sql` accepts only `SELECT`/`WITH` statements and runs in a read-only transaction
4. **Retry loop** — if the SQL fails, the agent sees the error and corrects up to `MAX_RETRIES` times
5. **Memory** — `InMemorySaver` keeps conversation history within the session for follow-up questions

---

## Project Structure

```
app.py                  — Streamlit chat interface
schema.yaml             — Database schema context for the LLM
src/
  agent.py              — LangChain agent, prompt, memory checkpointer
  tools.py              — run_sql tool with guard + retry logic
  db.py                 — Read-only PostgreSQL connection
  setup_database.py     — Demo data seeding + schema extraction
```

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | — | Required |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3-ultra-550b-a55b:free` | Any tool-calling model |
| `DATABASE_URL` | — | Full connection URL (overrides DB_* vars) |
| `DB_HOST` / `DB_PORT` | `localhost` / `5432` | Database host and port |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | demo values | Database credentials |
| `MAX_RETRIES` | `3` | SQL correction attempts on failure |
| `APP_PORT` | `8502` | Host port for Docker Compose |

---

## Example Questions

```
How many customers do we have?
What is the total amount of unpaid invoices?
Show the top 5 customers by total invoice amount.
How much did we spend on salaries last year?
Which country has the most customers?
```

---

## Safety

- `run_sql` only accepts `SELECT` / `WITH` — write keywords are rejected before execution
- Queries run inside a read-only PostgreSQL transaction (second layer of protection)
- For production: use a database role with `GRANT SELECT` only

---

## Local Development (without Docker)

```bash
docker compose up -d postgres        # database only
python -m venv .venv && .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.setup_database         # seed demo data
streamlit run app.py
```

---

## License

MIT

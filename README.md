# WhatsApp AI Assistant for Dental Clinics

A WhatsApp virtual receptionist for small clinics. It answers patient questions from the clinic's own FAQ using **retrieval-augmented generation (RAG)** with Claude, and books appointments through a guided conversation stored in SQLite.

> Portfolio project. The clinic ("Clínica Sorriso") and its data are fictional.

![CI](https://img.shields.io/badge/tests-19%20passing-brightgreen) ![Python](https://img.shields.io/badge/python-3.12-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688)

## Features

- **FAQ answers with RAG**: the FAQ (Markdown) is split into passages and indexed with a hand-written TF-IDF retriever; the best passages are sent to Claude, which answers in short Portuguese using only that context.
- **Works without an API key**: if no Claude credentials are set (or the call fails or is refused), the bot replies with the best FAQ passage, so it never goes silent.
- **Appointment booking**: a state machine (service → day → time → name) with free-slot calculation, Saturday hours, closed Sundays and a unique constraint that prevents double booking.
- **Human handoff** when the question is not in the knowledge base.
- **Production details of the WhatsApp Cloud API**: webhook verification (`hub.challenge`), `X-Hub-Signature-256` HMAC check, duplicate delivery protection, fast `200` responses.
- **Dry-run mode** for local development: replies are logged instead of sent.

## Architecture

```
WhatsApp ──► POST /webhook ──► Assistant.reply()
                                 ├─ greeting      → menu
                                 ├─ booking flow  → BookingFlow (SQLite)
                                 └─ question      → KnowledgeBase.search (TF-IDF)
                                                     └─► Responder (Claude | extractive)
                ◄── WhatsAppClient.send_text() ◄──┘
```

| File | Responsibility |
|---|---|
| `app/main.py` | FastAPI app factory, webhook, `/simulate`, `/appointments` (admin token) |
| `app/assistant.py` | Routes each message to the right handler |
| `app/knowledge.py` | Text normalization and TF-IDF retrieval |
| `app/llm.py` | `ClaudeResponder` and `ExtractiveResponder` behind one interface |
| `app/booking.py` | Booking state machine and SQLite storage |
| `app/whatsapp.py` | Webhook parsing, signature check, Cloud API client |

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # optional: add ANTHROPIC_API_KEY and WhatsApp keys
uvicorn app.main:app --reload
```

Try it without WhatsApp:

```bash
curl -X POST localhost:8000/simulate -H "Content-Type: application/json" \
     -d '{"phone": "5561999990000", "text": "vocês aceitam Amil?"}'
# {"reply": "Aceitamos os convênios OdontoPrev, Amil Dental e SulAmérica Odonto. ..."}
```

Or chat in the terminal: `python scripts/chat.py`

```
you> agendar
bot> Vamos agendar! Qual procedimento você deseja? 1. Avaliação 2. Limpeza 3. Clareamento 4. Urgência
you> 2
bot> Ótimo, Limpeza. Para qual dia? ...
you> 15/12
bot> Horários livres em 15/12: 1. 08:00 2. 09:00 ...
```

With Docker:

```bash
cp .env.example .env
docker compose up --build     # API on http://localhost:8000, bookings kept in a named volume
```

## Connect to WhatsApp

1. Create an app in Meta for Developers and add the WhatsApp product.
2. Put the token and phone number ID in `.env`, set `WHATSAPP_VERIFY_TOKEN` and `WHATSAPP_APP_SECRET`.
3. Expose the server (for example with a tunnel) and register `https://<your-host>/webhook` as the callback URL.

## Deploy

The app is one container plus a SQLite file, so a small VPS or any host that runs a
Docker image is enough (Render, Fly.io and Railway all work this way).

1. Build the image from this repository (`docker compose up -d --build` on a VPS).
2. Set the variables from `.env.example` on the host. `WHATSAPP_VERIFY_TOKEN`,
   `WHATSAPP_APP_SECRET` and `ADMIN_TOKEN` should be long random strings.
3. Mount a persistent disk at `/data`, where the bookings database is stored.
4. Serve it over HTTPS and register `https://<your-host>/webhook` in Meta for Developers.

To use another clinic's answers, replace `data/clinic_faq.md` or point `KNOWLEDGE_PATH` at
your own file.

## Tests

```bash
ruff check . && ruff format --check .
pytest -q
```

19 tests cover retrieval, date and time parsing, the full booking flow, double-booking protection, webhook verification, signature checks, duplicate deliveries and the Claude fallback paths (with a fake client, no network).

## Possible next steps

Embeddings instead of TF-IDF for larger knowledge bases, reminders 24 h before the appointment, Google Calendar sync, and an admin panel.

## License

MIT

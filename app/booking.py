"""Appointment booking as a small conversation state machine, stored in SQLite."""

from __future__ import annotations

import re
import sqlite3
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

SERVICES = ["Avaliação", "Limpeza", "Clareamento", "Urgência"]
WEEKDAY_SLOTS = ["08:00", "09:00", "10:00", "11:00", "14:00", "15:00", "16:00", "17:00"]
SATURDAY_SLOTS = ["08:00", "09:00", "10:00", "11:00"]

BOOKING_WORDS = ("agendar", "marcar", "consulta", "horario", "horário", "agenda")
CANCEL_WORDS = ("cancelar", "sair", "parar")


class BookingStore:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                patient_name TEXT NOT NULL,
                service TEXT NOT NULL,
                day TEXT NOT NULL,
                slot TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(day, slot)
            );
            CREATE TABLE IF NOT EXISTS conversations (
                phone TEXT PRIMARY KEY,
                step TEXT NOT NULL,
                service TEXT,
                day TEXT,
                slot TEXT
            );
            """
        )

    # --- conversation state ---
    def get_state(self, phone: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM conversations WHERE phone = ?", (phone,)).fetchone()
        return dict(row) if row else None

    def save_state(self, phone: str, step: str, **fields) -> None:
        current = self.get_state(phone) or {}
        current.update(fields)
        self.conn.execute(
            "INSERT OR REPLACE INTO conversations (phone, step, service, day, slot) "
            "VALUES (?, ?, ?, ?, ?)",
            (phone, step, current.get("service"), current.get("day"), current.get("slot")),
        )
        self.conn.commit()

    def clear_state(self, phone: str) -> None:
        self.conn.execute("DELETE FROM conversations WHERE phone = ?", (phone,))
        self.conn.commit()

    # --- appointments ---
    def taken_slots(self, day: str) -> set[str]:
        rows = self.conn.execute("SELECT slot FROM appointments WHERE day = ?", (day,))
        return {r["slot"] for r in rows}

    def book(self, phone: str, name: str, service: str, day: str, slot: str) -> bool:
        try:
            self.conn.execute(
                "INSERT INTO appointments (phone, patient_name, service, day, slot, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (phone, name, service, day, slot, datetime.now(UTC).isoformat(timespec="seconds")),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:  # someone else took the slot first
            return False

    def list_appointments(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM appointments ORDER BY day, slot")
        return [dict(r) for r in rows]


def slots_for(day: date) -> list[str]:
    if day.weekday() == 6:
        return []
    return SATURDAY_SLOTS if day.weekday() == 5 else WEEKDAY_SLOTS


def parse_day(text: str, today: date) -> date | None:
    """Accepts 'hoje', 'amanhã' or dd/mm (current or next year)."""
    t = text.lower().strip()
    if t == "hoje":
        return today
    if t in ("amanha", "amanhã"):
        return today + timedelta(days=1)
    match = re.search(r"(\d{1,2})[/\-.](\d{1,2})", t)
    if not match:
        return None
    d, m = int(match.group(1)), int(match.group(2))
    for year in (today.year, today.year + 1):
        try:
            candidate = date(year, m, d)
        except ValueError:
            return None
        if candidate >= today:
            return candidate
    return None


def parse_slot(text: str, options: list[str]) -> str | None:
    t = text.strip().lower()
    if t.isdigit() and 1 <= int(t) <= len(options):
        return options[int(t) - 1]
    match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*h?", t)
    if match:
        slot = f"{int(match.group(1)):02d}:{match.group(2) or '00'}"
        if slot in options:
            return slot
    return None


CLINIC_TZ = ZoneInfo("America/Sao_Paulo")


def clinic_today() -> date:
    """Today's date at the clinic, so 'hoje' is right even on a server running in UTC."""
    return datetime.now(CLINIC_TZ).date()


class BookingFlow:
    def __init__(self, store: BookingStore, today_fn=None):
        self.store = store
        self.today_fn = today_fn or clinic_today

    @staticmethod
    def wants_booking(text: str) -> bool:
        t = text.lower()
        return any(word in t for word in BOOKING_WORDS)

    def start(self, phone: str) -> str:
        self.store.save_state(phone, "service", service=None, day=None, slot=None)
        options = "\n".join(f"{i}. {s}" for i, s in enumerate(SERVICES, 1))
        return f"Vamos agendar! Qual procedimento você deseja?\n{options}"

    def handle(self, phone: str, text: str) -> str:
        if any(word in text.lower() for word in CANCEL_WORDS):
            self.store.clear_state(phone)
            return "Tudo bem, cancelei o agendamento. Se precisar, é só chamar!"

        state = self.store.get_state(phone)
        step = state["step"]
        today = self.today_fn()

        if step == "service":
            t = text.strip()
            service = None
            if t.isdigit() and 1 <= int(t) <= len(SERVICES):
                service = SERVICES[int(t) - 1]
            else:
                service = next((s for s in SERVICES if s.lower()[:5] in t.lower()), None)
            if not service:
                return "Não entendi. Responda com o número do procedimento (1 a 4)."
            self.store.save_state(phone, "day", service=service)
            return (
                f"Ótimo, {service}. Para qual dia? "
                "Responda com a data (ex: 15/12), 'hoje' ou 'amanhã'."
            )

        if step == "day":
            day = parse_day(text, today)
            if not day:
                return "Não consegui entender a data. Use o formato dia/mês, por exemplo 15/12."
            free = [s for s in slots_for(day) if s not in self.store.taken_slots(day.isoformat())]
            if not free:
                return f"Não temos horários livres em {day:%d/%m}. Pode escolher outro dia?"
            self.store.save_state(phone, "slot", day=day.isoformat())
            options = "\n".join(f"{i}. {s}" for i, s in enumerate(free, 1))
            return (
                f"Horários livres em {day:%d/%m}:\n{options}\nResponda com o número ou o horário."
            )

        if step == "slot":
            day = date.fromisoformat(state["day"])
            free = [s for s in slots_for(day) if s not in self.store.taken_slots(state["day"])]
            slot = parse_slot(text, free)
            if not slot:
                return "Esse horário não está disponível. Escolha um dos números da lista."
            self.store.save_state(phone, "name", slot=slot)
            return "Perfeito! Para finalizar, qual é o seu nome completo?"

        if step == "name":
            name = " ".join(text.split()).title()
            if len(name) < 3:
                return "Por favor, me diga seu nome completo."
            day = date.fromisoformat(state["day"])
            if not self.store.book(phone, name, state["service"], state["day"], state["slot"]):
                self.store.save_state(phone, "day")
                return (
                    "Que pena, esse horário acabou de ser ocupado. Para qual dia você quer tentar?"
                )
            self.store.clear_state(phone)
            return (
                f"Agendado, {name}! {state['service']} em {day:%d/%m} às {state['slot']}. "
                "Para cancelar ou remarcar, avise com 24 horas de antecedência."
            )

        self.store.clear_state(phone)
        return self.start(phone)

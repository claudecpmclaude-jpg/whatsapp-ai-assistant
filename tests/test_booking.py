from datetime import date

from app.booking import BookingFlow, BookingStore, parse_day, parse_slot

TODAY = date(2026, 12, 14)  # Monday


def test_parse_day():
    assert parse_day("amanhã", TODAY) == date(2026, 12, 15)
    assert parse_day("20/12", TODAY) == date(2026, 12, 20)
    assert parse_day("05/01", TODAY) == date(2027, 1, 5)  # past date rolls to next year
    assert parse_day("31/02", TODAY) is None
    assert parse_day("qualquer coisa", TODAY) is None


def test_parse_slot():
    options = ["08:00", "09:00", "14:00"]
    assert parse_slot("2", options) == "09:00"
    assert parse_slot("14h", options) == "14:00"
    assert parse_slot("13h", options) is None


def test_full_booking_flow(tmp_path):
    flow = BookingFlow(BookingStore(str(tmp_path / "db.sqlite")), lambda: TODAY)
    phone = "5561999990000"
    assert "procedimento" in flow.start(phone)
    assert "Para qual dia" in flow.handle(phone, "2")
    assert "08:00" in flow.handle(phone, "15/12")
    assert "nome" in flow.handle(phone, "1")
    reply = flow.handle(phone, "maria da silva")
    assert "Agendado, Maria Da Silva" in reply and "15/12" in reply
    assert flow.store.get_state(phone) is None
    assert flow.store.list_appointments()[0]["slot"] == "08:00"


def test_sunday_has_no_slots(tmp_path):
    flow = BookingFlow(BookingStore(str(tmp_path / "db.sqlite")), lambda: TODAY)
    flow.start("1")
    flow.handle("1", "1")
    assert "Não temos horários" in flow.handle("1", "20/12")  # 20/12/2026 is a Sunday


def test_taken_slot_is_not_offered(tmp_path):
    store = BookingStore(str(tmp_path / "db.sqlite"))
    store.book("x", "Ana", "Limpeza", "2026-12-19", "08:00")  # Saturday
    flow = BookingFlow(store, lambda: TODAY)
    flow.start("2")
    flow.handle("2", "2")
    reply = flow.handle("2", "19/12")
    assert "08:00" not in reply and "09:00" in reply


def test_cancel_resets_conversation(tmp_path):
    flow = BookingFlow(BookingStore(str(tmp_path / "db.sqlite")), lambda: TODAY)
    flow.start("3")
    assert "cancelei" in flow.handle("3", "cancelar")
    assert flow.store.get_state("3") is None

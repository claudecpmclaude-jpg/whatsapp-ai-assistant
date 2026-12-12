import os

from app.knowledge import KnowledgeBase, normalize

FAQ = os.path.join(os.path.dirname(__file__), "..", "data", "clinic_faq.md")


def test_normalize_removes_accents_and_stopwords():
    assert normalize("Qual é o horário de atendimento?") == ["horario", "atendimento"]


def test_search_finds_the_right_section():
    kb = KnowledgeBase.from_markdown(FAQ)
    assert kb.search("vocês aceitam amil?")[0][0].title == "Convênios"
    assert kb.search("quanto custa o clareamento")[0][0].title == "Clareamento dental"
    assert kb.search("tem estacionamento?")[0][0].title == "Estacionamento"


def test_search_returns_nothing_for_unrelated_question():
    kb = KnowledgeBase.from_markdown(FAQ)
    assert kb.search("qual a capital da França") == []

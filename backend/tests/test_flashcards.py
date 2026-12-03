import pytest

from app.services.flashcards import FlashcardPair, _parse_cards
from app.services.llm import LLMError


def test_parse_cards_accepts_object_wrapper():
    raw = {
        "cards": [
            {"front": "What is PCA?", "back": "Dimensionality reduction via orthogonal eigenvectors."},
            {"front": "What is overfitting?", "back": "Low training error but high generalization error."},
        ]
    }
    cards = _parse_cards(raw)
    assert len(cards) == 2
    assert isinstance(cards[0], FlashcardPair)
    assert cards[0].front == "What is PCA?"


def test_parse_cards_accepts_bare_list():
    raw = [{"front": "Q1", "back": "A1"}]
    cards = _parse_cards(raw)
    assert len(cards) == 1
    assert cards[0].back == "A1"


def test_parse_cards_rejects_empty_or_invalid():
    with pytest.raises(LLMError):
        _parse_cards({"cards": []})
    with pytest.raises(LLMError):
        _parse_cards({"wrong": 1})

from src.flashcard_actions import FlashcardActionsMixin


class DummyLabel:
    def __init__(self):
        self.text = ""
        self.kw = {}

    def config(self, **kwargs):
        self.kw.update(kwargs)
        self.text = kwargs.get("text", self.text)


class DummyVar:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class DummyStats:
    def __init__(self):
        self.updates = []

    def update_word_progress(self, word, is_correct):
        self.updates.append((word, is_correct))


class DummyEntry:
    english = "apple"
    turkish = "elma"


class DummyCard(FlashcardActionsMixin):
    def __init__(self):
        self.time_left = 10
        self.choice_var = DummyVar("yanlis")
        self.result_label = DummyLabel()
        self.correct_count = 0
        self.learning_stats = DummyStats()
        self.card_history = [{"answered": False}]
        self.current_index = 0
        self._pending_answer = "elma"
        self.answer_var = DummyVar("")
        self.current_entry = DummyEntry()

    def stop_timer(self):
        pass


def test_stuck_message_appears_only_after_answer_shown_and_repeated_wrong():
    card = DummyCard()
    entry = DummyEntry()

    # Wrong before answer shown: no stuck message
    card.check_multiple_choice(entry)
    assert "Yanlış!" in card.result_label.text
    assert "değişmiyor" not in card.result_label.text

    # Show answer (new info arrived)
    card.show_answer()

    # Wrong again for same word after answer shown: stuck message appears
    card.choice_var = DummyVar("yanlis2")
    card.time_left = 10
    card.card_history = [{"answered": False}]
    card.check_multiple_choice(entry)
    assert "Yanlış!" in card.result_label.text
    assert "Bu öğe birkaç turdur değişmiyor." in card.result_label.text

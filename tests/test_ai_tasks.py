from src.ai_tasks import AITaskMixin


class DummyAI(AITaskMixin):
    def __init__(self, response):
        self.response = response

    def make_request(self, prompt, max_tokens=None, temperature=None, timeout=None, system=None, cancel_event=None):
        return self.response


def test_generate_quiz_questions_returns_response():
    ai = DummyAI("1. Soru\nCevap: A")
    result = ai.generate_quiz_questions(["apple", "book", "run"], difficulty="medium")
    assert result == "1. Soru\nCevap: A"


def test_create_story_with_words_returns_response():
    ai = DummyAI("Title: Test\n\nStory text.\n\nÖzet:\nÖzet.")
    result = ai.create_story_with_words(["apple", "book"])
    assert "Title: Test" in result


def test_generate_quiz_requires_three_words():
    ai = DummyAI("x")
    result = ai.generate_quiz_questions(["a", "b"], difficulty="medium")
    assert "En az 3 kelime" in result

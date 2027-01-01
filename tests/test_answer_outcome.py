from src.answer_outcome import classify_answer, answer_outcome_message, AnswerOutcome


def test_classify_answer_fixed_order():
    assert classify_answer(is_correct=True).status == "correct"
    assert classify_answer(is_correct=False).status == "wrong"
    assert classify_answer(is_correct=False, skipped=True).status == "skipped"
    assert classify_answer(is_correct=False, unknown=True).status == "unknown"


def test_skipped_takes_priority_over_unknown_and_correct():
    outcome = classify_answer(is_correct=True, skipped=True, unknown=True)
    assert outcome.status == "skipped"
    assert outcome.reason_code == "user_skip"


def test_record_separate_from_ui_message():
    outcome = classify_answer(is_correct=False)
    assert isinstance(outcome, AnswerOutcome)
    assert outcome.status == "wrong"
    assert outcome.reason_code == "answered_wrong"
    assert answer_outcome_message(outcome) == "Yanlış!"
    assert outcome.ui_message == "Yanlış!"

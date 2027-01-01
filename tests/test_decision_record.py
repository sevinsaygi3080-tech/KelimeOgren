from src.decision_record import make_decision_record


def test_decision_record_to_dict():
    record = make_decision_record(
        entity="word:apple",
        before_state="question_shown",
        event="answer_checked",
        after_state="wrong",
        status="no",
        reason_code="answered_wrong",
        evidence="guess",
    )
    data = record.to_dict()
    assert data["entity"] == "word:apple"
    assert data["status"] == "no"
    assert data["after_state"] == "wrong"
    assert "T" in data["timestamp"]

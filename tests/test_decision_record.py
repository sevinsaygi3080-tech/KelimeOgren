from src.decision_record import make_decision_record


def test_decision_record_has_mvp_fields_and_dict():
    record = make_decision_record(
        entity="kelime:apple",
        before_state="visible",
        event="user_skipped",
        after_state="deferred",
        status="unknown",
        reason_code="missing_info",
        reason_note="Kullanıcı anlamı bilmiyor",
        evidence="ui_click",
    )

    data = record.to_dict()
    assert data["entity"] == "kelime:apple"
    assert data["before_state"] == "visible"
    assert data["event"] == "user_skipped"
    assert data["after_state"] == "deferred"
    assert data["status"] == "unknown"
    assert data["reason_code"] == "missing_info"
    assert data["reason_note"] == "Kullanıcı anlamı bilmiyor"
    assert data["evidence"] == "ui_click"
    assert "T" in data["timestamp"]

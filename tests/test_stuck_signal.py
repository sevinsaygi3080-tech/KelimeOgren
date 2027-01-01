from src.stuck_signal import evaluate_stuck_signal


def test_stuck_signal_requires_all_three_signals():
    # Aynı davranış tekrar ediyor + yeni bilgi geldi + davranış değişmedi -> stuck
    result = evaluate_stuck_signal(["skip", "skip"], new_info_arrived=True, behavior_changed=False)
    assert result.stuck_signal is True
    assert result.record == "stuck"
    assert result.message == "Bu öğe birkaç turdur değişmiyor."


def test_missing_new_info_is_only_repeat():
    result = evaluate_stuck_signal(["skip", "skip"], new_info_arrived=False, behavior_changed=False)
    assert result.stuck_signal is False
    assert result.record == "repeat"
    assert result.message == ""


def test_behavior_changed_is_only_repeat():
    result = evaluate_stuck_signal(["skip", "skip"], new_info_arrived=True, behavior_changed=True)
    assert result.stuck_signal is False
    assert result.record == "repeat"


def test_single_observation_is_not_stuck():
    result = evaluate_stuck_signal(["skip"], new_info_arrived=True, behavior_changed=False)
    assert result.stuck_signal is False
    assert result.record == "repeat"


def test_mixed_behaviors_is_not_stuck():
    result = evaluate_stuck_signal(["skip", "answer"], new_info_arrived=True, behavior_changed=False)
    assert result.stuck_signal is False
    assert result.record == "repeat"

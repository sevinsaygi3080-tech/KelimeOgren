from src.score_breakdown import mastery_breakdown, MASTERY_WEIGHTS_V1, MASTERY_VERSION


def test_mastery_breakdown_separates_observed_computed_assumed():
    b = mastery_breakdown(correct=3, total=5)
    assert b.observed == {"correct": 3, "total": 5}
    assert b.computed["mastery"] == 60.0
    assert b.computed["version"] == MASTERY_VERSION
    assert b.assumed["weights"] == MASTERY_WEIGHTS_V1
    assert b.assumed["mastery_threshold"] == 80
    assert b.assumed["weak_threshold"] == 60


def test_get_mastery_breakdown_wires_into_stats_summary():
    from src.learning_stats import LearningStats

    stats = object.__new__(LearningStats)
    stats.stats = {"elma": {"correct": 2, "total": 4, "last_practice": "2027-01-01"}}

    breakdown = stats.get_mastery_breakdown("elma")

    assert breakdown is not None
    assert breakdown.observed == {"correct": 2, "total": 4}
    assert breakdown.computed["mastery"] == 50.0


def test_mastery_breakdown_zero_total():
    b = mastery_breakdown(correct=0, total=0)
    assert b.observed == {"correct": 0, "total": 0}
    assert b.computed["mastery"] == 0.0

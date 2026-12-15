from silent_pattern_ai.pattern_signal import (
    backtest_record_qualifies,\n    build_evidence_meter,
    build_pattern_signal,
    evaluate_forward_events,
)


def test_event_study_accounts_for_round_trip_costs():
    result = evaluate_forward_events([100, 101, 102, 103, 104, 110], [0],
                                     direction="BULLISH", horizon_bars=5,
                                     cost_bps_per_side=5)
    assert result.events == 1
    assert result.mean_net_return < 0.10
    assert result.expectancy_positive


def test_event_study_skips_overlapping_events_and_out_of_range_events():
    result = evaluate_forward_events([100, 101, 102, 103, 104, 105, 106],
                                     [0, 1, 2, 6], direction="BULLISH",
                                     horizon_bars=2)
    assert result.events == 1


def test_event_study_rejects_invalid_prices_and_direction():
    import pytest
    with pytest.raises(ValueError):
        evaluate_forward_events([100, 0, 102], [0], direction="BULLISH")
    with pytest.raises(ValueError):
        evaluate_forward_events([100, 101], [0], direction="LONG")


def test_detector_unit_test_or_event_study_is_not_strategy_validation():
    assert not backtest_record_qualifies({"kind": "EVENT_STUDY", "events": 100})


def test_strategy_backtest_requires_sample_costs_oos_and_positive_edge():
    record = {"kind": "STRATEGY_BACKTEST", "closed_trades": 40,
              "net_expectancy": 0.002, "profit_factor": 1.4,
              "out_of_sample": True, "costs_included": True,
              "dataset_id": "core-btc-1h-v1", "report_id": "bt-001"}
    assert backtest_record_qualifies(record)
    assert not backtest_record_qualifies({**record, "closed_trades": 12})
    assert not backtest_record_qualifies({**record, "out_of_sample": False})


def test_unvalidated_patterns_force_wait_and_do_not_create_levels():
    patterns = [{"type": "CANDLESTICK", "direction": "BULLISH", "status": "CONFIRMED"}]
    result = build_pattern_signal(patterns, {}, stale=False, candle_count=500)
    assert result["position"] == "WAIT"
    assert result["bullish_count"] == 0
    assert result["trade_plan"] is None


def test_single_unvalidated_pattern_moves_meter_provisionally():
    result = build_evidence_meter(
        [{"type": "CANDLESTICK", "direction": "BULLISH", "status": "CONFIRMED"}],
        [], stale=False, candle_count=80,
    )
    assert result["score"] > 0
    assert result["pattern_count"] == 1
    assert result["validated_count"] == 0
    assert result["position"] in {"NEUTRAL", "BUY"}


def test_nearby_pivot_and_pattern_strengthen_same_direction():
    pattern = [{"type": "HARMONIC", "direction": "BULLISH", "status": "CONFIRMED"}]
    pivot = [{"kind": "SUPPORT", "bias": "BULLISH",
              "distance_fraction": 0.001, "weight": 0.75}]
    result = build_evidence_meter(pattern, pivot, stale=False, candle_count=100)
    assert result["score"] > 40
    assert result["evidence_state"] == "CONFLUENCE"
    assert result["pivot_count"] == 1


def test_conflicting_pattern_and_pivot_pull_meter_toward_neutral():
    pattern = [{"type": "ORDER_BLOCK", "direction": "BULLISH", "status": "ACTIVE"}]
    pivot = [{"kind": "RESISTANCE", "bias": "BEARISH",
              "distance_fraction": 0.001, "weight": 0.75}]
    result = build_evidence_meter(pattern, pivot, stale=False, candle_count=100)
    assert abs(result["score"]) < 10
    assert result["evidence_state"] == "CONFLICT"


def test_stale_or_insufficient_data_forces_wait():
    result = build_evidence_meter(
        [{"type": "HARMONIC", "direction": "BEARISH", "status": "CONFIRMED"}],
        [], stale=True, candle_count=500,
    )
    assert result["position"] == "WAIT / UNASSESSED"
    assert result["score"] == 0

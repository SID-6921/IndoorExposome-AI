"""
Unit tests for the alert-matching core, covering exactly the scenario
that caused the Dec 11 detection-definition bug: an alert fired in the
same timestamp as episode onset must NOT count as a detection, since it
isn't a prediction at that point, only a same-moment detection.

Every report in this repo (event_level_eval, exposure_burden) goes
through match_alerts_to_onsets in evaluate.py. These tests exercise
that one shared function directly.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import pandas as pd
from evaluate import consolidate_alerts, match_alerts_to_onsets, event_level_eval

HORIZON = 45


def test_alert_before_onset_counts_as_hit():
    # onset at t=100, alert at t=80 (20 minutes before onset, within horizon)
    onset_idx = [100]
    alert_idx = [80]
    credited, used = match_alerts_to_onsets(onset_idx, alert_idx, HORIZON)
    assert credited == {100: 80}
    assert used == {80}


def test_alert_at_same_timestamp_as_onset_does_not_count():
    # the exact bug: alert fires AT onset, not before it
    onset_idx = [100]
    alert_idx = [100]
    credited, used = match_alerts_to_onsets(onset_idx, alert_idx, HORIZON)
    assert credited == {}
    assert used == set()


def test_alert_after_onset_does_not_count():
    onset_idx = [100]
    alert_idx = [105]
    credited, used = match_alerts_to_onsets(onset_idx, alert_idx, HORIZON)
    assert credited == {}
    assert used == set()


def test_alert_outside_horizon_window_does_not_count():
    # alert fires 50 minutes before onset, horizon is only 45
    onset_idx = [100]
    alert_idx = [50]
    credited, used = match_alerts_to_onsets(onset_idx, alert_idx, HORIZON)
    assert credited == {}
    assert used == set()


def test_alert_inside_cooldown_window_is_suppressed_by_consolidate_alerts():
    # a candidate alert within the cooldown of a prior alert never fires at all
    score = np.zeros(200)
    score[50] = 1.0   # first candidate, fires
    score[55] = 1.0   # within cooldown of the t=50 alert (cooldown=30), must NOT fire
    score[90] = 1.0   # outside cooldown of t=50, fires
    alert = consolidate_alerts(score, threshold=1.0, cooldown=30)
    assert alert[50] == True
    assert alert[55] == False
    assert alert[90] == True
    assert alert.sum() == 2


def test_same_alert_not_double_credited_to_two_onsets():
    # one alert, two onsets close together; only the first-matched onset gets it
    onset_idx = [100, 110]
    alert_idx = [90]
    credited, used = match_alerts_to_onsets(onset_idx, alert_idx, HORIZON)
    assert credited == {100: 90}
    assert 110 not in credited


def test_event_level_eval_end_to_end_matches_the_shared_matcher():
    n = 200
    df = pd.DataFrame({
        "onset": [i == 100 for i in range(n)],
        "is_qualifying_run": [100 <= i <= 105 for i in range(n)],
    })
    alert_bool = np.zeros(n, dtype=bool)
    alert_bool[80] = True   # before onset: should be a hit, lead=20
    alert_bool[100] = True  # at onset: should NOT be a hit (inside qualifying run, suppressed, not false either)
    res = event_level_eval(df, alert_bool, horizon_min=HORIZON)
    assert res["n_episodes"] == 1
    assert res["n_hits"] == 1
    assert res["lead_times"] == [20]
    assert res["n_false"] == 0  # the t=100 alert is inside the qualifying run, not a false alert


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))

"""Tests for event counts, local hours, and person-to-stop aggregation."""

import numpy as np
import pandas as pd
import pytest

from questions.q05_collisions_stops_by_hour.functions import (
    hourly_comparison, prepare_collisions, prepare_stops,
)


def stop_rows():
    return pd.DataFrame({
        'LEA_RecordID': ['a', 'a', 'b', 'c', 'd', 'e'],
        'DateTimeSortable': [20210101003000, 20210101003000, 20220102140000,
                             20230101000000, 20211231235900, None],
        'City': ['Berkeley', 'Berkeley', 'Berkeley', 'Berkeley', 'Oakland', 'Berkeley'],
        'PrimaryReasonForStop': ['Other', ' Traffic Violation ', 'Other', 'Other', 'Other', 'Other'],
        'Longitude': [-122.27] * 6, 'Latitude': [37.87] * 6,
    })


def test_stops_count_events_in_local_window_and_use_any_person_reason():
    result = prepare_stops(stop_rows())
    assert len(result) == 2
    assert result['hour'].tolist() == [0, 14]
    assert result['person_rows'].tolist() == [2, 1]
    assert result['traffic_stop'].tolist() == [True, False]
    assert str(result.loc[0, 'date'].date()) == '2021-01-01'


def test_conflicting_stop_locations_are_missing():
    raw = stop_rows()
    raw.loc[1, 'Longitude'] = -122.29
    result = prepare_stops(raw)
    assert result.loc[0, ['longitude', 'latitude']].isna().all()


def test_reused_record_id_at_different_times_is_two_events():
    raw = stop_rows().iloc[[0, 2]].copy()
    raw['LEA_RecordID'] = 'same'
    assert len(prepare_stops(raw)) == 2


def test_missing_stop_id_raises():
    raw = stop_rows()
    raw.loc[0, 'LEA_RecordID'] = None
    with pytest.raises(ValueError, match='LEA_RecordID'):
        prepare_stops(raw)


def test_collision_window_retains_missing_hours_and_rejects_invalid_hours():
    raw = pd.DataFrame({
        'ObjectId': range(6),
        'Date': ['2020-12-31', '2021-01-01', '2022-12-31', '2023-01-01', '2021-06-01', 'bad'],
        'Hour': [10, 0, 23, 10, 24, 5], 'longitude': [-122.27] * 6, 'latitude': [37.87] * 6,
    })
    result = prepare_collisions(raw)
    assert result['event_id'].tolist() == ['1', '2', '4']
    assert result['hour'].iloc[:2].tolist() == [0, 23]
    assert pd.isna(result['hour'].iloc[2])
    raw.loc[1, 'ObjectId'] = 0
    with pytest.raises(ValueError, match='unique'):
        prepare_collisions(raw)


def test_hourly_comparison_keeps_zero_hours_and_separate_denominators():
    collisions = pd.DataFrame({'hour': [0, 0, 23, None, 24, 1.5]})
    stops = pd.DataFrame({'hour': [0, 12], 'traffic_stop': [True, False]})
    result = hourly_comparison(collisions, stops)
    assert result['hour'].tolist() == list(range(24))
    assert result.loc[1, 'collisions'] == 0
    assert result['collisions'].sum() == 3
    assert result['stops'].sum() == 2
    assert result.loc[0, 'collisions_share'] == pytest.approx(2 / 3)
    assert result.loc[0, 'stops_share'] == .5
    assert result.loc[0, 'traffic_stops_share'] == 1
    assert result.loc[0, 'stop_minus_collision_pp'] == pytest.approx(-100 / 6)


def test_empty_hourly_groups_have_missing_shares():
    result = hourly_comparison(pd.DataFrame({'hour': []}),
                               pd.DataFrame({'hour': [], 'traffic_stop': pd.Series(dtype=bool)}))
    assert result['collisions'].sum() == 0
    assert np.isnan(result['collisions_share']).all()

"""Check geography, complete area counts, and correlation edge cases."""

import pandas as pd
import pytest
from shapely.geometry import box, mapping

from questions.q06_collisions_stops_by_area.functions import (
    assign_beats, association_summary, summarize_beats,
)


def boundaries():
    return {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'Sector': name}, 'geometry': mapping(polygon)}
        for name, polygon in [('1', box(0, 0, 1, 1)), ('2', box(1, 0, 2, 1))]
    ]}


def test_assignment_retains_rows_and_audits_missing_outside_and_shared_boundaries():
    events = pd.DataFrame({'longitude': [.5, 1.5, 1, 3, None, 0],
                           'latitude': [.5, .5, .5, .5, .5, .5]}, index=[10, 20, 30, 40, 50, 60])
    result = assign_beats(events, boundaries())
    assert result.index.tolist() == events.index.tolist()
    assert result['beat'].iloc[:2].tolist() == ['1', '2']
    assert result['area_status'].tolist() == [
        'assigned', 'assigned', 'multiple_beats', 'outside_beats', 'missing_coordinates', 'assigned']
    assert result['beat'].iloc[2:5].isna().all()
    assert result['beat'].iloc[5] == '1'


def test_duplicate_beat_ids_fail():
    data = boundaries()
    data['features'][1]['properties']['Sector'] = '1'
    with pytest.raises(ValueError, match='unique'):
        assign_beats(pd.DataFrame({'longitude': [], 'latitude': []}), data)


def test_all_beats_retained_and_zero_collision_ratio_is_missing():
    collisions = pd.DataFrame({'beat': ['1', '1', None]})
    stops = pd.DataFrame({'beat': ['1', '2', '2']})
    result = summarize_beats(collisions, stops, ['1', '2', '3'])
    assert result['collisions'].tolist() == [2, 0, 0]
    assert result['traffic_stops'].tolist() == [1, 2, 0]
    assert result.loc[0, 'stops_per_collision'] == .5
    assert pd.isna(result.loc[1, 'stops_per_collision'])
    assert result['collisions_share'].sum() == pytest.approx(1)
    assert result['traffic_stops_share'].sum() == pytest.approx(1)


def test_unknown_beat_is_not_silently_dropped():
    with pytest.raises(ValueError, match='absent'):
        summarize_beats(pd.DataFrame({'beat': ['9']}), pd.DataFrame({'beat': []}), ['1'])


def test_association_and_leave_one_out_for_known_linear_counts():
    result = association_summary(pd.DataFrame({'collisions': [1, 2, 3, 4], 'traffic_stops': [2, 4, 6, 8]}))
    assert result['n_beats'] == 4
    for key in ['pearson_r', 'spearman_rho', 'leave_one_out_r_min', 'leave_one_out_r_max']:
        assert result[key] == pytest.approx(1)


def test_constant_counts_and_too_few_beats_have_no_correlation():
    for frame in [pd.DataFrame({'collisions': [1, 1, 1], 'traffic_stops': [2, 3, 4]}),
                  pd.DataFrame({'collisions': [1, 2], 'traffic_stops': [2, 3]})]:
        result = association_summary(frame)
        assert pd.isna(result['pearson_r'])
        assert pd.isna(result['spearman_rho'])

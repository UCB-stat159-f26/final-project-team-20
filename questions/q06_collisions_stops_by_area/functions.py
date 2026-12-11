"""Assign BPD events to the Hub's beat polygons and compare area counts."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr
from shapely import covers, points
from shapely.geometry import shape


def assign_beats(events: pd.DataFrame, boundaries: dict) -> pd.DataFrame:
    """Assign each event to exactly one WGS84 police-beat polygon.

    Parameters
    ----------
    events : pandas.DataFrame
        Event rows with longitude and latitude in decimal degrees.
    boundaries : dict
        GeoJSON FeatureCollection from the Hub's Police Beats item; Sector
        identifies each beat. The same fixed polygons apply to both datasets.

    Returns
    -------
    pandas.DataFrame
        Input rows plus beat and area_status. Missing/invalid coordinates,
        locations outside all polygons, and points covered by multiple beats
        receive no beat. Boundary points covered by one polygon are retained.
    """
    result = events.copy()
    features = boundaries['features']
    ids = [str(f['properties']['Sector']) for f in features]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('Beat identifiers must be nonempty and unique.')
    longitude = pd.to_numeric(result['longitude'], errors='coerce').to_numpy(dtype=float, na_value=np.nan)
    latitude = pd.to_numeric(result['latitude'], errors='coerce').to_numpy(dtype=float, na_value=np.nan)
    good = (np.isfinite(longitude) & np.isfinite(latitude)
            & (np.abs(longitude) <= 180) & (np.abs(latitude) <= 90))
    positions = np.flatnonzero(good)
    locations = points(longitude[good], latitude[good])
    matches = np.zeros(len(result), dtype=int)
    labels = np.full(len(result), None, dtype=object)
    for beat, feature in zip(ids, features):
        polygon = shape(feature['geometry'])
        if polygon.is_empty or not polygon.is_valid:
            raise ValueError(f'Invalid geometry for beat {beat}.')
        matched = positions[covers(polygon, locations)]
        matches[matched] += 1
        labels[matched] = beat
    status = np.full(len(result), 'missing_coordinates', dtype=object)
    status[good] = 'outside_beats'
    status[matches > 1] = 'multiple_beats'
    status[matches == 1] = 'assigned'
    labels[matches != 1] = None
    result['beat'] = pd.array(labels, dtype='string')
    result['area_status'] = status
    return result


def summarize_beats(
    collisions: pd.DataFrame, traffic_stops: pd.DataFrame, beat_ids: list[str]
) -> pd.DataFrame:
    """Compare assigned event counts on a complete list of police beats.

    Parameters
    ----------
    collisions, traffic_stops : pandas.DataFrame
        Assigned collision and traffic-stop events containing beat.
    beat_ids : list[str]
        All identifiers in the fixed boundary layer, including empty beats.

    Returns
    -------
    pandas.DataFrame
        One row per beat with counts, within-dataset shares, share difference,
        and traffic stops per collision. A zero collision denominator yields
        a missing ratio. Unassigned records do not enter count denominators.
    """
    ids = [str(b) for b in beat_ids]
    if len(ids) != len(set(ids)):
        raise ValueError('Beat identifiers must be unique.')
    result = pd.DataFrame({'beat': ids})
    for name, frame in [('collisions', collisions), ('traffic_stops', traffic_stops)]:
        values = frame['beat'].dropna().astype(str)
        if not set(values).issubset(ids):
            raise ValueError('Assigned beat is absent from the boundary list.')
        counts = values.value_counts().reindex(ids, fill_value=0).to_numpy(dtype=int)
        result[name] = counts
        result[f'{name}_share'] = counts / counts.sum() if counts.sum() else np.nan
    result['stop_minus_collision_pp'] = 100 * (result['traffic_stops_share'] - result['collisions_share'])
    result['stops_per_collision'] = result['traffic_stops'] / result['collisions'].replace(0, np.nan)
    return result


def association_summary(counts: pd.DataFrame) -> dict:
    """Summarize descriptive correlations and sensitivity to one omitted beat.

    Parameters
    ----------
    counts : pandas.DataFrame
        Complete beat counts containing collisions and traffic_stops.

    Returns
    -------
    dict
        Number of beats, Pearson r, Spearman rho, and min/max Pearson r when
        omitting each beat. Correlations are missing for fewer than three beats
        or constant counts. No independence-based p-values are calculated.
    """
    def correlation(frame, method):
        x, y = frame['collisions'], frame['traffic_stops']
        if len(frame) < 3 or x.nunique() < 2 or y.nunique() < 2:
            return np.nan
        return float(method(x, y).statistic)

    leave_one_out = [correlation(counts.drop(index=i), pearsonr) for i in counts.index]
    finite = [r for r in leave_one_out if np.isfinite(r)]
    return {
        'n_beats': len(counts), 'pearson_r': correlation(counts, pearsonr),
        'spearman_rho': correlation(counts, spearmanr),
        'leave_one_out_r_min': min(finite) if finite else np.nan,
        'leave_one_out_r_max': max(finite) if finite else np.nan,
    }

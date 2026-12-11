"""Refresh the police-beat boundaries listed in the supplied BPD Hub catalog."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

URL = ('https://services7.arcgis.com/vIHhVXjE1ToSg0Fz/arcgis/rest/services/'
       'Balanced_Beats_V2/FeatureServer/0/query')


def main():
    """Save the Hub's beat GeoJSON and its download provenance."""
    params = {'f': 'geojson', 'where': '1=1', 'outFields': '*', 'outSR': 4326}
    session = requests.Session()
    session.mount('https://', HTTPAdapter(max_retries=Retry(total=2, backoff_factor=1)))
    response = session.get(URL + '?f=geojson&where=1%3D1&outFields=*&outSR=4326', timeout=30)
    response.raise_for_status()
    data = response.json()
    if data.get('type') != 'FeatureCollection' or not data.get('features') or data.get('exceededTransferLimit'):
        raise ValueError('Incomplete police-beat download.')
    destination = Path(__file__).with_name('data')
    destination.mkdir(exist_ok=True)
    path = destination / 'police_beats.geojson'
    path.write_text(json.dumps(data, separators=(',', ':')) + '\n')
    manifest = {
        'hub': 'https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search',
        'catalog_group': '871752e5363e4daaa254752b581a5ee5',
        'item_id': '7b1491d61e424674972f98c582afc374',
        'url': URL, 'parameters': params, 'features': len(data['features']),
        'retrieved_utc': datetime.now(timezone.utc).isoformat(),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    (destination / 'sources.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    main()

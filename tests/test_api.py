from xml.etree import ElementTree

from fastapi.testclient import TestClient
import pytest

from atlas.api import app

client = TestClient(app)


def test_comparison_on_evaluated_snapshot():
    result = client.get('/api/compare', params={'left': 'caffeine', 'right': 'theobromine'})
    assert result.status_code == 200
    data = result.json()
    assert data['left']['predictions']['benchmark_partition'] == 'calibration'
    assert not data['left']['predictions']['in_domain']
    assert {m['kind'] for m in data['citations']} == {'Structure identity'}
    assert all(s['url'].startswith('https://') and s['text'] for s in data['evidence'])
    assert data['evidence']
    assert set(data['right']['predictions']['models']) == {'graph_gnn', 'descriptor_ridge', 'fingerprint_rf', 'train_mean'}
    assert all(row['delta'] == pytest.approx(row['right'] - row['left']) for row in data['descriptors'])
    assert data['similarity'] == client.get('/api/compare?left=theobromine&right=caffeine').json()['similarity']


def test_search_media_and_scored_neighbours():
    assert client.get('/api/catalog?q=2519').json()['molecules'][0]['id'] == 'caffeine'
    ranked = client.get('/api/similarity/vanillin').json()['neighbors']
    scores = [r['similarity'] for r in ranked]
    assert 0 < len(scores) == len(client.get('/api/catalog').json()['molecules']) - 1
    assert scores == sorted(scores, reverse=True)
    assert all(r['id'] != 'vanillin' for r in ranked)
    for url in ['/api/structures/molecule/caffeine.svg?against=theobromine', ranked[0]['svg_url']]:
        res = client.get(url)
        assert res.status_code == 200 and ElementTree.fromstring(res.content).tag.endswith('svg')
    assert '$$$$' in client.get('/api/structures/molecule/caffeine.sdf').text
    protein = client.get('/api/proteins/caffeine').json()['records'][0]
    assert protein['accession'] == 'P29274'
    assert 'ATOM ' in client.get(protein['structure_url']).text
    assert client.get('/api/proteins/ethanol').json()['records'] == []


def test_invalid_ids_and_inputs():
    assert client.get('/api/compare?right=caffeine').status_code == 422
    assert client.get('/api/molecules/absent').status_code == 404
    assert client.get('/api/structures/protein/xxxx.pdb').status_code == 404
    assert client.post('/api/ask', json={'question': ' ', 'molecule_ids': []}).status_code == 422
    assert client.post('/api/ask', json={'question': 'Compare polarity', 'molecule_ids': ['absent']}).status_code == 404
    assert client.get('/api/literature', params={'q': 'x' * 321}).status_code == 422


def test_benchmark_and_grounded_answer():
    scores = client.get('/api/models').json()
    assert sum(scores['counts'].values()) == 1117
    assert scores['counts']['test'] == 111
    assert scores['max_train_test_similarity'] < 0.85
    answer = client.post('/api/ask', json={'question': 'How does temperature affect solubility?', 'molecule_ids': ['caffeine', 'theobromine']}).json()
    assert answer['uncertainty'] and answer['answer']
    assert {r['source_id'] for r in answer['statements']} == {r['id'] for r in answer['citations']}


def test_comparison_answer_distinguishes_model_from_experiment(monkeypatch):
    monkeypatch.delenv('LLM_BASE_URL', raising=False)
    monkeypatch.delenv('LLM_MODEL', raising=False)
    result = client.post('/api/ask', json={'question': 'Compare predicted solubility and its experimental context', 'molecule_ids': ['caffeine', 'theobromine']})
    assert result.status_code == 200
    answer = result.json()
    assert 'ATLAS-GINE' in answer['answer']
    assert 'reported experiment' in {row['kind'] for row in answer['citations']}
    assert 'model prediction' in {row['kind'] for row in answer['citations']}
    assert answer['paragraphs']


def test_live_inference_agrees_with_evaluated_snapshot(monkeypatch):
    monkeypatch.setenv('ATLAS_PREDICTION_MODE', 'snapshot')
    snapshot = client.get('/api/molecules/caffeine').json()['predictions']
    monkeypatch.setenv('ATLAS_PREDICTION_MODE', 'live')
    response = client.get('/api/molecules/caffeine')
    assert response.status_code == 200
    live = response.json()['predictions']
    assert live['inference_mode'] == 'live'
    assert live['benchmark_partition'] == snapshot['benchmark_partition']
    for name, values in snapshot['models'].items():
        assert live['models'][name] == pytest.approx(values, abs=1e-5)

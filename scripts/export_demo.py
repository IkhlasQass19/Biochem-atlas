"""Freeze catalog-only outputs of the evaluated checkpoints for a lightweight demo."""
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from atlas.catalog import load_catalog
from atlas.chemistry import CHEMISTRY_VERSION, standardize
from atlas.graph import predict_graph
from atlas.training import predict


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    classical = ROOT / 'artifacts/classical.joblib'
    graph = ROOT / 'artifacts/graph.pt'
    split = ROOT / 'reports/split.csv'
    split_sha256 = digest(split)
    reports = {key: ROOT / f'reports/{key}.json' for key in ('classical', 'graph')}
    checkpoints = {'classical': classical, 'graph': graph}
    for key, path in reports.items():
        report = json.loads(path.read_text())
        if report['split_sha256'] != split_sha256 or report['checkpoint_sha256'] != digest(checkpoints[key]):
            raise ValueError(f'{key} checkpoint, training split and report must be from the same run')
    with split.open() as stream:
        membership = {row['smiles']: row['split'] for row in csv.DictReader(stream)}
    molecules = {}
    for molecule in load_catalog():
        smiles = standardize(molecule['smiles'])
        baselines = predict(smiles, classical, expected_split_sha256=split_sha256)
        graph_output = predict_graph(smiles, graph, classical, expected_split_sha256=split_sha256)
        molecules[molecule['id']] = {
            'smiles': smiles,
            'benchmark_partition': membership.get(smiles, 'absent'),
            'baselines': baselines,
            'graph': graph_output,
        }
    snapshot = {
        'schema_version': 1,
        'representation': CHEMISTRY_VERSION,
        'target': 'log10(mol/L)',
        'split_sha256': split_sha256,
        'checkpoints_sha256': {'classical': digest(classical), 'graph': digest(graph)},
        'reports_sha256': {p.name: digest(p) for p in (ROOT / 'reports/classical.json', ROOT / 'reports/graph.json')},
        'molecules': molecules,
    }
    destination = ROOT / 'data/demo_predictions.json'
    temporary = destination.with_suffix('.tmp')
    temporary.write_text(json.dumps(snapshot, indent=2, allow_nan=False) + '\n')
    temporary.replace(destination)


if __name__ == '__main__':
    main()

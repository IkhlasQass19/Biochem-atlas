"""HTTP interface for the evaluated, catalog-scoped scientific explorer."""
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from rdkit import DataStructs

from .catalog import load_catalog
from .chemistry import CHEMISTRY_VERSION, DESCRIPTOR_UNITS, descriptors, fingerprint, standardize

ROOT = Path(__file__).resolve().parents[1]
CATALOG = {item['id']: item for item in load_catalog()}
NAMES = {
    'molecular_weight': 'Molecular weight', 'logp': 'Estimated logP',
    'hbd': 'Hydrogen bond donors', 'hba': 'Hydrogen bond acceptors', 'tpsa': 'Polar surface area',
}
MODEL_NAMES = {
    'graph_gnn': 'Bond-aware graph network', 'descriptor_ridge': 'Descriptor ridge',
    'fingerprint_rf': 'Fingerprint Random Forest', 'train_mean': 'Training mean',
}
app = FastAPI(title='BioChem Atlas AI', version='1.0.0',
              description='Research exploration of a curated molecular catalog and the ESOL benchmark.')
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r'^[a-z0-9-]+$')]


class EvidenceQuestion(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    molecule_ids: list[Identifier] = Field(min_length=1, max_length=2)
    question: str = Field(min_length=3, max_length=320)


def member(identifier):
    if identifier not in CATALOG:
        raise HTTPException(404, 'This molecule is outside the curated catalog.')
    return CATALOG[identifier]


@lru_cache(maxsize=1)
def release():
    """Serve one checked set of descriptors, model outputs and matching evaluation reports."""
    demo = json.loads((ROOT / 'data/demo_predictions.json').read_text())
    if demo['representation'] != CHEMISTRY_VERSION or demo['schema_version'] != 1:
        raise RuntimeError('Incompatible prediction snapshot. Re-export the evaluated run.')
    reports = {}
    for name in ('classical', 'graph'):
        raw = (ROOT / 'reports' / f'{name}.json').read_bytes()
        report = json.loads(raw)
        if (demo['reports_sha256'][f'{name}.json'] != hashlib.sha256(raw).hexdigest()
                or report['split_sha256'] != demo['split_sha256']
                or report['checkpoint_sha256'] != demo['checkpoints_sha256'][name]):
            raise RuntimeError('Prediction snapshot and evaluation reports belong to different runs.')
        reports[name] = report
    return demo, reports


@lru_cache(maxsize=4)
def _verify_checkpoint(path, expected, modification_time):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError('Model checkpoint digest differs from the evaluated run')


def _evaluated_outputs(canonical, frozen, demo):
    mode = os.getenv('ATLAS_PREDICTION_MODE', 'snapshot')
    if mode == 'snapshot':
        return frozen['baselines'], frozen['graph'], mode
    if mode != 'live':
        raise HTTPException(503, 'Set ATLAS_PREDICTION_MODE to snapshot or live.')
    from .graph import predict_graph
    from .training import predict
    paths = {'classical': ROOT / 'artifacts/classical.joblib', 'graph': ROOT / 'artifacts/graph.pt'}
    try:
        for name, path in paths.items():
            _verify_checkpoint(path, demo['checkpoints_sha256'][name], path.stat().st_mtime_ns)
        expected = demo['split_sha256']
        baselines = predict(canonical, paths['classical'], expected_split_sha256=expected)
        graph = predict_graph(canonical, paths['graph'], paths['classical'], expected_split_sha256=expected)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(503, 'Live inference needs the matching evaluated checkpoints and reports.') from exc
    return baselines, graph, mode


def molecule(identifier, peer=None):
    entry = member(identifier)
    demo = release()[0]
    frozen = demo['molecules'][identifier]
    canonical = standardize(entry['smiles'])
    if canonical != frozen['smiles']:
        raise RuntimeError('Catalog structure changed since prediction export.')
    baselines, graph, mode = _evaluated_outputs(canonical, frozen, demo)
    models = {**baselines['models'], 'graph_gnn': {
        'value': graph['value'], 'lower': graph['interval'][0], 'upper': graph['interval'][1],
    }}
    uri = f'/api/structures/molecule/{identifier}'
    return {**entry, 'smiles': canonical, 'descriptors': descriptors(canonical),
            'predictions': {**baselines, 'models': models, 'inference_mode': mode, 'benchmark_partition': frozen['benchmark_partition']},
            'svg_url': uri + '.svg' + (f'?against={peer}' if peer else ''), 'sdf_url': uri + '.sdf'}


@app.get('/api/health')
def health():
    release()
    return {'status': 'ok', 'catalog_size': len(CATALOG)}


@app.get('/api/catalog')
def catalog(q: Annotated[str, Query(max_length=100)] = ''):
    needle = q.strip().casefold()
    return {'molecules': [x for x in CATALOG.values() if needle in x['name'].casefold()
                          or needle == str(x['pubchem_cid'])]}


@app.get('/api/molecules/{identifier}')
def get_molecule(identifier: Identifier):
    return molecule(identifier)


@app.get('/api/structures/molecule/{identifier}.svg')
def get_svg(identifier: Identifier, against: Identifier | None = None):
    from .structures import comparison_svg, mol_svg
    smiles = member(identifier)['smiles']
    svg = comparison_svg(smiles, member(against)['smiles']) if against else mol_svg(smiles)
    return Response(svg, media_type='image/svg+xml', headers={'Cache-Control': 'public, max-age=86400'})


@app.get('/api/structures/molecule/{identifier}.sdf')
def get_sdf(identifier: Identifier):
    from .structures import mol_sdf
    return Response(mol_sdf(member(identifier)['smiles']), media_type='chemical/x-mdl-sdfile')


@app.get('/api/structures/protein/{pdb_id}.pdb')
def get_pdb(pdb_id: str):
    from .biology import protein_pdb
    try:
        return Response(protein_pdb(pdb_id.upper()), media_type='chemical/x-pdb')
    except (ValueError, KeyError, FileNotFoundError):
        raise HTTPException(404, 'No curated structure for this PDB accession.')


@app.get('/api/proteins/{identifier}')
def get_proteins(identifier: Identifier):
    from .biology import protein_records
    member(identifier)
    return {'records': protein_records(identifier),
            'note': 'Co-crystal coordinates document a ligand in an experimental structure. They do not measure affinity or establish a physiological effect. An empty result means this catalog has no curated record.'}


@app.get('/api/similarity/{identifier}')
def similarity(identifier: Identifier):
    query = fingerprint(member(identifier)['smiles'])
    rows = [{'id': x['id'], 'name': x['name'],
             'similarity': DataStructs.TanimotoSimilarity(query, fingerprint(x['smiles'])),
             'svg_url': f"/api/structures/molecule/{x['id']}.svg"}
            for x in CATALOG.values() if x['id'] != identifier]
    return {'query': identifier, 'neighbors': sorted(rows, key=lambda x: (-x['similarity'], x['name'])),
            'metric': 'Tanimoto · 2,048-bit chiral Morgan fingerprint · radius 2',
            'limitation': 'Scores measure overlap of encoded atom environments in this catalog. They cannot establish solubility, shared targets or biological activity.'}


@app.get('/api/models')
def models():
    _, reports = release()
    baseline, graph = reports['classical'], reports['graph']
    scores = {'graph_gnn': {'test': graph['test_metrics'], 'interval': graph['interval']},
              **baseline['models']}
    return {'models': [{'id': key, 'label': label, **scores[key]['test'],
                        'coverage': scores[key]['interval']['coverage'],
                        'mean_width': scores[key]['interval']['mean_width']} for key, label in MODEL_NAMES.items()],
            'counts': baseline['counts'], 'nominal_coverage': baseline['interval_level'],
            'max_train_test_similarity': baseline['max_cross_partition_tanimoto']['train/test'],
            'split_sha256': baseline['split_sha256'],
            'notes': ['All models used the same unique parent structures and held-out test set.',
                      'Calibration radii come from a separate partition. Coverage can shift on new chemical families.',
                      'Each benchmark label summarizes measured aqueous solubility; assay conditions vary.']}


def evidence_item(source):
    return {'id': source['id'], 'title': source['title'], 'url': source['url'],
            'text': source['passage'], 'origin': source['origin'], 'kind': source['kind'], 'license': source['license']}


@app.get('/api/compare')
def compare(left: Identifier = 'caffeine', right: Identifier = 'theobromine'):
    from .evidence import search_literature
    a, b = molecule(left, right), molecule(right, left)
    if left == right:
        raise HTTPException(422, 'Choose two distinct molecules.')
    rows = []
    for key, label in NAMES.items():
        av, bv = a['descriptors'][key], b['descriptors'][key]
        rows.append({'key': key, 'label': label, 'unit': DESCRIPTOR_UNITS[key],
                     'left': av, 'right': bv, 'delta': bv - av})
    sim = DataStructs.TanimotoSimilarity(fingerprint(a['smiles']), fingerprint(b['smiles']))
    donors, psa = rows[2], rows[4]
    name_a, name_b = a['name'], b['name']
    notes = [f"Calculated polar surface area is {psa['left']:.2f} Å² for {name_a.lower()} and {psa['right']:.2f} Å² for {name_b.lower()}. Their hydrogen bond donor counts are {donors['left']} and {donors['right']}, respectively."]
    if {left, right} == {'caffeine', 'theobromine'}:
        notes.append('One ring nitrogen carries a methyl group in caffeine and a hydrogen in theobromine. This accounts for the extra donor site in theobromine in the catalog structures.')
    notes.append('The solubility calculation also depends on patterns learned from ESOL. A difference in one descriptor cannot establish the cause of a solubility difference.')
    ga, gb = a['predictions']['models']['graph_gnn'], b['predictions']['models']['graph_gnn']
    pred_notes = [f"The graph model gives {name_b} a logS of {gb['value']:.2f} versus {ga['value']:.2f} for {name_a}. Both are predictions from the evaluated checkpoint."]
    if max(ga['lower'], gb['lower']) <= min(ga['upper'], gb['upper']):
        pred_notes.append('The individual prediction intervals overlap. These intervals quantify single-molecule errors and cannot test the difference between this pair.')
    results = search_literature(left, right, live=False, include_records=True)
    evidence = [evidence_item(s) for s in results['sources']]
    return {'left': a, 'right': b, 'descriptors': rows, 'similarity': sim, 'notes': notes,
            'prediction_notes': pred_notes, 'evidence': evidence,
            'citations': [{'title': f"{x['name']} · PubChem CID {x['pubchem_cid']}", 'url': x['source_url'], 'kind': 'Structure identity'} for x in (a,b)],
            'evidence_status': results['status'], 'evidence_warnings': results['warnings']}


@app.get('/api/literature')
def literature(q: Annotated[str, Query(max_length=320)] = '', left: Identifier = 'caffeine',
               right: Identifier | None = None, live: bool = False):
    from .evidence import search_literature
    member(left)
    if right:
        member(right)
    result = search_literature(left, right, query=q, live=live)
    return {'items': [evidence_item(s) for s in result['sources']], 'status': result['status'],
            'warnings': result['warnings'], 'mode': result['mode']}


def _comparison_evidence(ids):
    entries = [molecule(identifier) for identifier in ids]
    link = (f"/api/compare?left={ids[0]}&right={ids[1]}" if len(ids) == 2
            else f"/api/molecules/{ids[0]}")
    identities = ' / '.join(entry['name'] for entry in entries)
    descriptor_notes, model_notes = [], []
    for entry in entries:
        d, p = entry['descriptors'], entry['predictions']
        descriptor_notes.append(
            f"For {entry['name']}, the hydrogen bond donor and acceptor counts are {d['hbd']} and {d['hba']}. "
            f"The calculated polar surface area is {d['tpsa']:.2f} Å², the estimated logP is {d['logp']:.2f}, "
            f"and the molecular weight is {d['molecular_weight']:.2f} g/mol for the represented parent."
        )
        model = p['models']['graph_gnn']
        model_notes.append(
            f"The graph model predicts a logS of {model['value']:.2f} for {entry['name']} "
            f"(nominal 90% interval {model['lower']:.2f} to {model['upper']:.2f} in log₁₀(mol/L))."
        )
    return [
        {'id': 'ATLAS-RDKIT', 'kind': 'calculated descriptor', 'title': f'Calculated descriptors · {identities}',
         'passage': ' '.join(descriptor_notes), 'url': link, 'origin': 'BioChem Atlas / RDKit',
         'license': 'Project-calculated values from the catalog structures.'},
        {'id': 'ATLAS-GINE', 'kind': 'model prediction', 'title': f'Predicted solubility · {identities}',
         'passage': ' '.join(model_notes), 'url': link, 'origin': 'BioChem Atlas / ESOL checkpoint',
         'license': 'Prediction from the evaluated project checkpoint.'},
    ]


@app.post('/api/ask')
def ask(payload: EvidenceQuestion):
    from .evidence import explain
    ids = list(dict.fromkeys(payload.molecule_ids))
    for identifier in ids:
        member(identifier)
    result = explain(ids[0], ids[1] if len(ids) > 1 else None, question=payload.question,
                     context_sources=_comparison_evidence(ids))
    statements = result['statements']
    used = {statement['source_id'] for statement in statements}
    return {'answer': result['answer'], 'paragraphs': result['paragraphs'],
            'citations': [evidence_item(s) for s in result['sources'] if s['id'] in used],
            'statements': statements, 'uncertainty': result['uncertainty'], 'mode': result['mode'],
            'warnings': result['warnings'], 'status': result['status']}

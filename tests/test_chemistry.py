import csv
import json

import numpy as np
import pytest
from rdkit import DataStructs

from atlas.catalog import load_catalog
from atlas.chemistry import DESCRIPTOR_UNITS, descriptors, fingerprint, fingerprint_array, standardize
from atlas.ingest import main, write_dataset


@pytest.mark.parametrize('raw', ['', 'garbage', 'C1', '[Na+].[Cl-]', 'CCO.CCN', '*CC',
                                 'CCO annotation', 'C' * 257, None])
def test_invalid_or_ambiguous(raw):
    with pytest.raises(ValueError):
        standardize(raw)


def test_parent_identity_and_charge():
    assert standardize('[Na+].CC(=O)[O-]') == standardize('[O-]C(C)=O')
    assert standardize('CC(=O)O') != standardize('CC(=O)[O-]')
    assert standardize('C[C@H](O)C(=O)O') != standardize('C[C@@H](O)C(=O)O')
    assert standardize('[CH3:1][OH:2]') == standardize('CO')
    assert standardize('C1=CC=CC=C1') == standardize('c1ccccc1')


def test_descriptor_values_and_representation():
    props = descriptors('CCO')
    assert props.keys() == DESCRIPTOR_UNITS.keys()
    assert props['molecular_weight'] == pytest.approx(46.069, abs=0.01)
    assert props['tpsa'] == pytest.approx(20.23, abs=0.01)
    assert props['hba'] == props['hbd'] == 1
    assert props['logp'] == pytest.approx(-0.0014, abs=0.01)
    vec = fingerprint_array('CCO')
    assert vec.shape == (2048,) and vec.dtype == np.uint8
    assert set(np.flatnonzero(vec)) == set(fingerprint('OCC').GetOnBits())
    assert DataStructs.TanimotoSimilarity(fingerprint('CCO'), fingerprint('OCC')) == 1


def test_curated_catalog():
    catalog = load_catalog()
    assert all(c['source_url'].endswith('/' + str(c['pubchem_cid'])) for c in catalog)
    for field in ('id', 'pubchem_cid'):
        assert len({c[field] for c in catalog}) == len(catalog)
    assert len({standardize(c['smiles']) for c in catalog}) == len(catalog)


def test_all_rows_traceable(tmp_path):
    rows = [{'s': s, 'measurement': y} for s, y in [('CCO', '1.0'), ('OCC', '2.0'), ('C1', '')]]
    output = tmp_path / 'import'
    manifest = write_dataset(rows, output, smiles_column='s', provenance={'source': 'test'})
    assert manifest['counts'] == {'accepted': 1, 'duplicate': 1, 'invalid': 1}
    audit = [json.loads(line) for line in (output / 'audit.jsonl').read_text().splitlines()]
    assert audit[1]['first_record'] == 1 and audit[1]['input']['measurement'] == '2.0'
    assert 'reason' in audit[2]
    with (output / 'structures.csv').open() as handle:
        assert len(list(csv.DictReader(handle))) == 1
    with pytest.raises(FileExistsError):
        write_dataset([], output, smiles_column='s', provenance={})


def test_bad_csv_does_not_publish_partial_dataset(tmp_path):
    source, target = tmp_path / 'input.csv', tmp_path / 'result'
    source.write_text('smiles,name\nCCO,ethanol\nCO,sample,extra\n')
    with pytest.raises(ValueError):
        main(['csv', str(source), str(target), '--source', 'test', '--license', 'fixture'])
    assert not target.exists()

from xml.etree.ElementTree import fromstring

import numpy as np
import pytest
from rdkit import Chem

from atlas.biology import fetch_uniprot, protein_pdb, protein_records
from atlas.catalog import load_catalog
from atlas.structures import comparison_svg, mol_sdf, mol_svg


@pytest.mark.parametrize(('molecule', 'code', 'ligand', 'residue', 'accession', 'resolution'), [
    ('caffeine', '3RFM', 'CFF', 330, 'P29274', 3.6),
    ('theobromine', '2EFJ', '37T', 502, 'A4GE70', 2.0),
])
def test_measured_structures(molecule, code, ligand, residue, accession, resolution):
    record, = protein_records(molecule)
    assert record['pdb_id'] == code and record['accession'] == accession
    assert record['chain_id'] == 'A' and record['ligand_residue'] == residue
    assert record['evidence_type'] == 'Experimental co-crystal'
    assert record['resolution_angstrom'] == resolution
    assert record['ligand_code'] == ligand
    assert record['observed_chain_residues'] > 200
    assert any(line.startswith('HETATM') and line[17:20] == ligand and int(line[22:26]) == residue
               for line in protein_pdb(code).splitlines())
    assert record['structure_url'] == f'/api/structures/protein/{code}.pdb'


def test_missing_curated_evidence_and_ids():
    assert protein_records('vanillin') == []
    with pytest.raises(ValueError):
        protein_pdb('../../etc/passwd')
    with pytest.raises(ValueError):
        fetch_uniprot('arbitrary')


def test_coordinates_and_colors():
    caffeine, other = [r['smiles'] for r in load_catalog()[:2]]
    assert fromstring(mol_svg(caffeine)).tag.endswith('svg')
    assert comparison_svg(caffeine, caffeine) == mol_svg(caffeine)
    highlighted = comparison_svg(caffeine, other)
    assert fromstring(highlighted).tag.endswith('svg') and '<ellipse' in highlighted
    block = mol_sdf(caffeine)
    mol = Chem.MolFromMolBlock(block)
    assert block.rstrip().endswith('$$$$') and mol.GetConformer().Is3D()
    assert np.ptp(mol.GetConformer().GetPositions()[:, 2]) > 0
    mol_sdf.cache_clear()
    assert mol_sdf(caffeine) == block


def test_comparison_aligns_shared_ring_in_both_directions(monkeypatch):
    from atlas import structures

    # Ignore N–H substitution in this query for the shared xanthine backbone.
    core = Chem.MolFromSmarts('n1cnc2c1c(=O)nc(=O)n2')
    ring_coordinates = []
    original_draw = structures._draw

    def capture(mol, *args):
        indices = mol.GetSubstructMatch(core)
        assert len(indices) == core.GetNumAtoms()
        ring_coordinates.append(mol.GetConformer().GetPositions()[list(indices)])
        return original_draw(mol, *args)

    monkeypatch.setattr(structures, '_draw', capture)
    structures.comparison_svg.cache_clear()
    first, second = [r['smiles'] for r in load_catalog()[:2]]
    structures.comparison_svg(first, second)
    structures.comparison_svg(second, first)
    assert len(ring_coordinates) == 2
    np.testing.assert_allclose(*ring_coordinates, atol=1e-6)

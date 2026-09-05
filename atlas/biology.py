"""Retrieve versioned protein annotations and verify curated experimental structures."""
import argparse
import hashlib
import io
import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.request import urlopen

from Bio.PDB import PDBParser

DATA = Path(__file__).resolve().parents[1] / 'data' / 'biology'


def _complexes() -> list[dict]:
    return json.loads((DATA / 'complexes.json').read_text(encoding='utf-8'))


def fetch_uniprot(accession: str) -> dict:
    """Retrieve the UniProtKB record for one accession linked to a curated structure."""
    if accession not in {row['accession'] for row in _complexes()}:
        raise ValueError('No curated protein matches this accession')
    url = f'https://rest.uniprot.org/uniprotkb/{accession}.json'
    with urlopen(url, timeout=20) as response:
        raw = response.read(2_000_001)
        release = response.headers.get('X-UniProt-Release')
    if len(raw) > 2_000_000:
        raise ValueError('Unexpected UniProtKB response size')
    data = json.loads(raw)
    if data['primaryAccession'] != accession:
        raise ValueError('Unexpected UniProtKB accession')
    return {
        'accession': accession, 'name': data['proteinDescription']['recommendedName']['fullName']['value'],
        'organism': data['organism']['scientificName'], 'gene': data['genes'][0]['geneName']['value'],
        'sequence_length': data['sequence']['length'], 'uniprot_url': f'https://www.uniprot.org/uniprotkb/{accession}',
        'source_url': url, 'uniprot_release': release, 'entry_version': data['entryAudit']['entryVersion'],
        'retrieved': datetime.now(timezone.utc).date().isoformat(), 'source_sha256': hashlib.sha256(raw).hexdigest(),
    }


@lru_cache(maxsize=8)
def protein_pdb(pdb_id: str) -> str:
    pdb_id = pdb_id.upper()
    entry = next((e for e in _complexes() if e['pdb_id'] == pdb_id), None)
    if entry is None:
        raise ValueError('Unknown structure identifier')
    raw = (DATA / f'{pdb_id}.pdb').read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry['sha256']:
        raise ValueError(f'Structure checksum mismatch for {pdb_id}')
    return raw.decode('ascii')


@lru_cache(maxsize=8)
def _protein_record(molecule_id: str, pdb_id: str) -> dict:
    entry = next(e for e in _complexes() if (e['molecule_id'], e['pdb_id']) == (molecule_id, pdb_id))
    text = protein_pdb(pdb_id)
    parsed = PDBParser(QUIET=True).get_structure(pdb_id, io.StringIO(text))
    chain = parsed[0][entry['chain_id']]
    ligand = chain[('H_' + entry['ligand_code'], entry['ligand_residue'], ' ')]
    if ligand.get_resname() != entry['ligand_code']:
        raise ValueError('Coordinate ligand identity mismatch')
    ref_lines = [line.split() for line in text.splitlines() if line.startswith('DBREF ')]
    mapped = any(row[2] == chain.id and row[5:7] == ['UNP', entry['accession']] for row in ref_lines)
    if not mapped:
        raise ValueError('Coordinate chain lacks the cited UniProtKB mapping')
    annotation = json.loads((DATA / (entry['accession'] + '.json')).read_text(encoding='utf-8'))
    return {
        **entry, **annotation, 'evidence_type': 'Experimental co-crystal',
        'pdb_url': f'https://www.rcsb.org/structure/{pdb_id}',
        'structure_url': f'/api/structures/protein/{pdb_id}.pdb',
        'method': parsed.header['structure_method'].upper(),
        'resolution_angstrom': parsed.header['resolution'],
        'observed_chain_residues': sum(1 for residue in chain if residue.id[0] == ' '),
    }


def protein_records(molecule_id: str) -> list[dict]:
    return [dict(_protein_record(molecule_id, row['pdb_id'])) for row in _complexes()
            if row['molecule_id'] == molecule_id]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Fetch a curated UniProtKB annotation as JSON')
    parser.add_argument('accession', choices=[r['accession'] for r in _complexes()])
    options = parser.parse_args()
    print(json.dumps(fetch_uniprot(options.accession), ensure_ascii=False, indent=2))

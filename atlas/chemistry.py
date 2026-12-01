"""A shared, explicitly versioned chemical representation for analysis and learning."""
from functools import lru_cache

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem import Crippen, Descriptors, Lipinski, rdFingerprintGenerator, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize

CHEMISTRY_VERSION = 'parent-v1'
FP_RADIUS = 2
FP_SIZE = 2048
DESCRIPTOR_UNITS = {
    'molecular_weight': 'g/mol',
    'logp': 'dimensionless',
    'hbd': 'count',
    'hba': 'count',
    'tpsa': 'Å²',
}
_MORGAN = rdFingerprintGenerator.GetMorganGenerator(radius=FP_RADIUS, fpSize=FP_SIZE, includeChirality=True)


def standardize(smiles: str) -> str:
    """Return a single sanitized carbon-containing parent, retaining specified stereo and charge."""
    if not isinstance(smiles, str) or not smiles.strip() or len(smiles) > 4096:
        raise ValueError('Expected a nonempty SMILES string of at most 4096 characters')
    return _standardize(smiles.strip())


@lru_cache(maxsize=4096)
def _standardize(smiles: str) -> str:
    parser = Chem.SmilesParserParams()
    parser.parseName = False
    parser.allowCXSMILES = False
    try:
        mol = Chem.MolFromSmiles(smiles, parser)
        if mol is None or not 1 <= mol.GetNumAtoms() <= 256:
            raise ValueError('Structure could not be sanitized or exceeds the 256-atom limit')
        if any(atom.GetAtomicNum() == 0 for atom in mol.GetAtoms()):
            raise ValueError('Unspecified atoms are unsupported')
        for atom in mol.GetAtoms():
            atom.SetAtomMapNum(0)
        clean = rdMolStandardize.Cleanup(mol)
        organic = [frag for frag in Chem.GetMolFrags(clean, asMols=True)
                   if any(atom.GetAtomicNum() == 6 for atom in frag.GetAtoms())]
        if len(organic) != 1:
            raise ValueError('Expected one carbon-containing component after cleanup')
        parent = organic[0]
        Chem.SanitizeMol(parent)
        return Chem.MolToSmiles(parent, canonical=True, isomericSmiles=True)
    except RuntimeError as exc:
        raise ValueError('RDKit could not standardize this structure') from exc


def _parent(smiles: str) -> Chem.Mol:
    return Chem.MolFromSmiles(standardize(smiles))


def descriptors(smiles: str) -> dict[str, float | int]:
    """Calculate 2D descriptors for the selected chemical form."""
    mol = _parent(smiles)
    return {
        'molecular_weight': Descriptors.MolWt(mol),
        'logp': Crippen.MolLogP(mol),
        'hbd': Lipinski.NumHDonors(mol),
        'hba': Lipinski.NumHAcceptors(mol),
        'tpsa': rdMolDescriptors.CalcTPSA(mol),
    }


def fingerprint(smiles: str) -> DataStructs.ExplicitBitVect:
    """Fold radius-2 atom environments into a 2,048-bit chiral Morgan fingerprint."""
    return _MORGAN.GetFingerprint(_parent(smiles))


def fingerprint_array(smiles: str) -> np.ndarray:
    return _MORGAN.GetFingerprintAsNumPy(_parent(smiles))

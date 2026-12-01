"""2D depictions and deterministic illustrative 3D conformers."""
from functools import lru_cache

from rdkit import Chem
from rdkit.Chem import AllChem, rdDepictor, rdFMCS
from rdkit.Chem.Draw import rdMolDraw2D

from .chemistry import standardize


def _draw(mol: Chem.Mol, atoms=(), bonds=()) -> str:
    canvas = rdMolDraw2D.MolDraw2DSVG(420, 240)
    options = canvas.drawOptions()
    options.clearBackground = False
    options.padding = 0.12
    options.setHighlightColour((0.98, 0.72, 0.36))
    rdMolDraw2D.PrepareAndDrawMolecule(canvas, mol, highlightAtoms=list(atoms), highlightBonds=list(bonds))
    canvas.FinishDrawing()
    return canvas.GetDrawingText()


@lru_cache(maxsize=128)
def mol_svg(smiles: str) -> str:
    return _draw(Chem.MolFromSmiles(standardize(smiles)))


@lru_cache(maxsize=128)
def comparison_svg(smiles: str, other_smiles: str) -> str:
    """Highlight heavy atoms/bonds outside one common graph; implicit H is omitted."""
    first = standardize(smiles)
    second = standardize(other_smiles)
    if first == second:
        return mol_svg(first)
    mol = Chem.MolFromSmiles(first)
    partner = Chem.MolFromSmiles(second)
    ordered = [mol, partner] if first < second else [partner, mol]
    common = rdFMCS.FindMCS(
        ordered, timeout=1, ringMatchesRingOnly=True, completeRingsOnly=True,
        atomCompare=rdFMCS.AtomCompare.CompareElements, bondCompare=rdFMCS.BondCompare.CompareOrderExact,
    )
    if common.canceled:
        return mol_svg(first)
    if common.numAtoms == 0:
        return _draw(mol, range(mol.GetNumAtoms()), range(mol.GetNumBonds()))
    query = Chem.MolFromSmarts(common.smartsString)
    matches = mol.GetSubstructMatch(query)
    if not matches:
        return mol_svg(first)
    reference = ordered[0]
    rdDepictor.Compute2DCoords(reference)
    if mol is not reference:
        reference_matches = reference.GetSubstructMatch(query)
        if not reference_matches:
            return mol_svg(first)
        try:
            # The mapping is (reference atom index, target atom index).
            rdDepictor.GenerateDepictionMatching2DStructure(mol, reference, list(zip(reference_matches, matches)))
        except (ValueError, RuntimeError):
            return mol_svg(first)
    shared_atoms = set(matches)
    shared_bonds = {
        mol.GetBondBetweenAtoms(matches[bond.GetBeginAtomIdx()], matches[bond.GetEndAtomIdx()]).GetIdx()
        for bond in query.GetBonds()
    }
    return _draw(mol, [a.GetIdx() for a in mol.GetAtoms() if a.GetIdx() not in shared_atoms],
                 [b.GetIdx() for b in mol.GetBonds() if b.GetIdx() not in shared_bonds])


@lru_cache(maxsize=128)
def mol_sdf(smiles: str) -> str:
    mol = Chem.AddHs(Chem.MolFromSmiles(standardize(smiles)))
    params = AllChem.ETKDGv3()
    params.randomSeed = 2026
    params.numThreads = 1
    if AllChem.EmbedMolecule(mol, params) < 0:
        raise ValueError('RDKit could not generate a 3D conformer for this molecule')
    mol.SetProp('_Name', 'Calculated conformer (ETKDGv3)')
    return Chem.MolToMolBlock(mol) + '$$$$\n'

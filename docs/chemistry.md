# From a structure record to reproducible features

## Import and audit

From the repository root, run the first command to import the bundled structures. The second command accepts another CSV and requires a source and terms statement.

```bash
python -m atlas.ingest catalog runs/catalog-v1
python -m atlas.ingest csv your_compounds.csv runs/import-v1 --smiles-column smiles \
  --source 'original dataset URL or DOI' --license 'original dataset terms'
```

Each new output directory contains three files.

| File | What you can inspect |
| --- | --- |
| `structures.csv` | One standardized parent per unique structure, five calculated descriptors, and the indices of the bits set in its Morgan fingerprint. |
| `audit.jsonl` | Original input fields for every source record, the normalized parent when available, status and an exclusion reason or reference to the first equivalent row. |
| `manifest.json` | Source and terms, input SHA-256 digest, representation settings, counts, units and RDKit version. |

The general importer preserves duplicate measurements in the audit. Differences between records can reflect experimental conditions or different physical forms. A downstream training pipeline must resolve these differences explicitly before assigning targets or partitions.

## Chemical identity

SMILES encodes a graph of atoms and bonds with optional stereochemical information. More than one string can encode the same molecule. Version `parent-v1` uses RDKit sanitization and cleanup, removes atom-map annotations, keeps the only carbon-containing fragment, and writes canonical isomeric SMILES. Inputs with zero or multiple carbon-containing fragments, unspecified atoms, or over 256 parsed atoms are outside the importer's scope. Inorganic counterions and waters of hydration can disappear in this procedure. Specified stereochemistry, isotope labels and the formal charge of the cleaned parent contribute to its identity. RDKit cleanup can normalize functional groups and reionize a structure. The pipeline does not select a solution-phase protomer or enumerate tautomers. Two distinct tautomers may remain distinct.

For example, sodium acetate yields an acetate anion as its parent. All computed descriptors belong to acetate in that represented form. An experimental measurement on sodium acetate has additional information about the salt, solvent, pH and temperature. Keep the raw record when interpreting these measurements. [RDKit standardization reference](https://rdkit.org/docs/source/rdkit.Chem.MolStandardize.rdMolStandardize.html)

## Calculated descriptors

| Output | Definition and interpretation |
| --- | --- |
| `molecular_weight` | RDKit MolWt in g/mol, including hydrogens. Uses conventional average atomic masses for natural elemental composition and explicit isotopes where specified. |
| `logp` | Wildman–Crippen estimate of the base-10 logarithm of the octanol/water partition coefficient, dimensionless. Atom-type contributions approximate lipophilicity. Interpreting an ionized structure requires caution. Measuring a pH-dependent distribution coefficient requires additional information. |
| `hbd`, `hba` | Counts of hydrogen-bond donor and acceptor sites using RDKit's Lipinski definitions. A donor site bearing several hydrogens can count once. Counts cannot identify actual hydrogen bonds in a solvent or protein. |
| `tpsa` | RDKit's default topological polar surface area in Å², based on 2D atom fragments. The default includes polar N and O environments. It is independent of the molecule's displayed 3D conformer. |

Caffeine and theobromine illustrate what a structural comparison can establish. Replacing an N-methyl substituent with N–H changes the elemental composition and exposes a donor site. Those structural differences are directly calculable. The change in aqueous solubility also depends on hydration, ionization and solid-state packing, so its magnitude requires a separate measurement or a clearly labelled prediction. [Caffeine](https://pubchem.ncbi.nlm.nih.gov/compound/2519) · [Theobromine](https://pubchem.ncbi.nlm.nih.gov/compound/5429) · [Wildman and Crippen](https://doi.org/10.1021/ci990307l) · [RDKit descriptor definitions](https://www.rdkit.org/docs/RDKit_Book.html)

## Neighbourhood similarity

The Morgan algorithm iteratively encodes atom-centred environments. Here it includes environments out to two bonds and incorporates available chirality. Each hashed environment sets one of 2,048 bits. For two bit sets A and B, Tanimoto similarity is the number of shared bits divided by the number in their union. A value of one means identical sets under this representation. Folding may produce collisions, and bit sets lose counts of repeated environments. Similarity rankings can change with radius, fingerprint length, chirality choices and the candidate collection. A high score does not establish a measured physical property or protein relationship. [RDKit fingerprint reference](https://www.rdkit.org/docs/RDKit_Book.html#morgan-and-feature-morgan-fingerprints)

## Catalog provenance and terms

The 2026-12-01 curated snapshot in `data/catalog.json` contains ten public PubChem records. Each entry retains its compound identifier, source URL and the structure SMILES displayed by PubChem. The snapshot contains identifiers and representations only. The descriptors and fingerprints are generated locally. PubChem attributes content to contributors and points to contributor-specific terms. Recheck record provenance before importing or redistributing additional annotations or structures. The source code licence does not determine third-party data rights. [PubChem download and attribution guidance](https://pubchem.ncbi.nlm.nih.gov/docs/downloads)

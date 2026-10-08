# Data provenance

## ESOL benchmark

The benchmark uses the MoleculeNet distribution of measured aqueous solubility. The target is `log10(S / [1 mol/L])`. A difference of one log unit corresponds to a tenfold change in molar solubility. The CSV also contains Delaney's historical predictions and several precalculated descriptors. Only the measured column supplies labels. SMILES supply the model inputs. [DeepChem benchmark documentation](https://deepchem.readthedocs.io/en/2.8.0/api_reference/moleculenet.html#delaney-datasets)

| Item | Pinned snapshot |
| --- | --- |
| Relative path | `data/delaney-processed.csv` |
| Structure and record ID | `smiles`, `Compound ID` |
| Target field | `measured log solubility in mols per litre` |
| Raw records | 1,128 |
| Measured range before curation | −11.60 to +1.58 log units |
| Size | 96,699 bytes |
| SHA-256 | `8c06a76f0c6487d29ab0f903e6a7a7139f189ab3c1178f159c8be8964602f189` |

John S. Delaney compiled the original supporting information for *ESOL: Estimating Aqueous Solubility Directly from Molecular Structure* (2004). Its ACS Figshare deposit contains 1,144 rows and identifies the licence as **CC BY-NC 4.0**. Retain attribution and the licence for noncommercial reuse. DeepChem's processed file selects 1,128 rows, changes the order and headers, and includes calculated fields. We matched every distributed record to the original supplement by trimmed compound name, verified identical stripped SMILES, and checked measured logS agreement to within 10⁻⁸. The raw DeepChem bytes here retain its ordering and formatting. Credit Delaney for the underlying observations and the MoleculeNet and DeepChem teams for benchmark distribution. The code licence for DeepChem applies to its software. [Original dataset and licence notice](https://acs.figshare.com/articles/dataset/ESOL_Estimating_Aqueous_Solubility_Directly_from_Molecular_Structure/7944677) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · [Original article](https://doi.org/10.1021/ci034243x) · [MoleculeNet article](https://doi.org/10.1039/C7SC02664A)

The fetch script uses DeepChem's public endpoint, with a byte-identical Git commit as a fallback. It validates the expected length, checksum, schema and row count. Repeated calls verify the existing snapshot. It applies no label transformations. Use the offline check to detect edits before training. [DeepChem download](https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/delaney-processed.csv) · [Versioned file](https://github.com/deepchem/deepchem/blob/108af2176a5f876c2df1df922baadb02d647c826/datasets/delaney-processed.csv)

```bash
python scripts/fetch_esol.py
python scripts/fetch_esol.py --check
```

For an independent raw-parser check, install `deepchem==2.8.0` in a supported Python 3.11 environment, then run the following. DeepChem's CSVLoader reads the entire file in source order. The audit compares every identifier, unmodified SMILES, raw target and sample weight before any splitting or normalization.

```bash
python scripts/fetch_esol.py --check --deepchem
```

The audit passed on all 1,128 records under CPython 3.11.18 with DeepChem 2.8.0, NumPy 1.26.4, pandas 2.2.3 and RDKit 2025.9.4. It found agreement on raw targets within an absolute tolerance of 10⁻⁷ and exact agreement on identifiers, SMILES and sample weights.

### Scientific limits

The raw CSV lacks per-row pH, temperature, solid form, sample preparation, and measurement uncertainty. Ionizable compounds and different crystal forms can have different solubilities under different conditions. Standardizing a parent molecule can discard a counterion that influences the measurement. Deduplication can also hide conflicting replicate values, so evaluate the curated target alongside the curation audit. An aggregate error on a curated benchmark estimates performance under its sampling and splitting protocol. It does not establish the solubility of a particular physical sample.

## Source terms for the explorer

| Provider | Reused information | Attribution and limits |
| --- | --- | --- |
| PubChem | Compound identifiers and structure records | Follow the CID to the depositing sources. Annotations can carry source-specific terms. [Download and reuse policies](https://pubchem.ncbi.nlm.nih.gov/docs/downloads) |
| UniProt | Protein accessions and record descriptions | Credit the UniProt Consortium and include the record accession. UniProt applies CC BY 4.0 to its copyrightable database content. [UniProt licence](https://www.uniprot.org/help/license) |
| Worldwide Protein Data Bank | Archived atom coordinates and experimental structure records | PDB archive data files carry CC0 1.0. Credit depositors and cite the original structure paper where possible. A ligand in a deposited structure supplies evidence about that sample and experimental context. [wwPDB usage policies](https://www.wwpdb.org/about/usage-policies) |
| Europe PMC | Publications and bibliographic metadata | Follow each publication's copyright and licence terms when reusing passages. A search hit alone establishes a bibliographic match. [Europe PMC copyright](https://europepmc.org/Copyright) |

The two bundled fitted checkpoints, catalog model outputs and evaluation figure derive from this attributed noncommercial ESOL run. The classical checkpoint includes training fingerprints for similarity-based applicability checks. The figure plots the held-out benchmark against fitted predictions. Retain the attribution and upstream noncommercial terms when sharing these materials.

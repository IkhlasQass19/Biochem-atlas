# Reading structural evidence

PubChem identifies the catalog compounds. The two records below connect those structures to deposited ligands, protein chains and primary experimental papers. The dashboard opens the actual archived coordinates, including the surrounding protein and other resolved components. The ligand is selected by its PDB author chain, residue identifier and chemical component code.

| Catalog entry | PDB and UniProtKB | Deposited evidence | Scope |
| --- | --- | --- | --- |
| Caffeine (CID 2519) | [3RFM](https://www.rcsb.org/structure/3RFM) · [P29274](https://www.uniprot.org/uniprotkb/P29274) | X-ray diffraction at 3.60 Å. Chain A contains CFF 330. | Engineered, thermostabilised human adenosine A2A receptor construct. The DBREF mapping spans reference residues 1–317. [Doré et al.](https://doi.org/10.1016/j.str.2011.06.014) |
| Theobromine (CID 5429) | [2EFJ](https://www.rcsb.org/structure/2EFJ) · [A4GE70](https://www.uniprot.org/uniprotkb/A4GE70) | X-ray diffraction at 2.00 Å. Chain A contains 37T 502 and the cofactor product SAH. | Coffee-plant methyltransferase from *Coffea canephora*. The DBREF mapping spans reference residues 1–384. [McCarthy and McCarthy](https://doi.org/10.1104/pp.106.094854) |

A refinement model places atoms in a conformation consistent with measured diffraction data. Resolution, occupancy, disorder and the experimental construct limit the interpretation. The examples establish a documented ligand–protein association in each crystal. Inferring potency, exposure or physiological effects requires independent evidence. The two examples involve different proteins. An empty record list means this snapshot has no curated complex for the selected compound.

## Reproducing the evidence view

`data/biology/complexes.json` records the mappings, structure SHA-256 digests, depositors and primary publications. The byte-for-byte PDB-format coordinate files came from the version currently served by the archive on 2026-12-01. BioPython verifies the named chain and ligand residue, looks up the chain's UniProt DBREF, and reads the experimental method and resolution from the structure. Unresolved residues can make the count of observed amino acids shorter than either the construct or canonical reference sequence.

The UniProtKB summaries in `data/biology/` retain the source release, entry version, accession, retrieval date, and SHA-256 of the complete original JSON response. To inspect current metadata online, run the command below and compare its output to the snapshot before updating a record. [UniProt REST API](https://www.uniprot.org/help/api) · [3RFM coordinates](https://files.rcsb.org/download/3RFM.pdb) · [2EFJ coordinates](https://files.rcsb.org/download/2EFJ.pdb)

```bash
python -m atlas.biology P29274
```

The wwPDB releases archive data files under CC0 1.0. Credit the structure depositors and cited authors. Protein metadata was selected from UniProtKB, © The UniProt Consortium, licensed under CC BY 4.0. The summaries omit sequence, annotation histories and unrelated fields. [wwPDB usage policies](https://www.wwpdb.org/about/usage-policies) · [UniProt copyright](https://www.uniprot.org/help/license) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Calculated molecule views

The flat structure comes from the same standardized parent that supplies the descriptor calculations. In comparison mode amber highlights atoms and bonds outside one maximum common substructure. RDKit matches atom elements and exact bond orders with complete-ring matching. Implicit hydrogen differences, charge, stereochemical changes and alternate valid alignments need separate inspection. Symmetric structures can have several equally large alignments. The application uses canonical molecule ordering and one match per structure. It fixes the matched atoms of both molecules to the same reference coordinates, including when their display order is reversed. Each panel scales to fit the available space. A one-second substructure search timeout or an unsuccessful alignment returns a plain depiction.

Small-molecule 3D uses RDKit ETKDGv3 with explicit hydrogens and a fixed seed. It generates one illustrative conformer of the standardized parent. Stored PDB coordinates describe a separate experimental structure and may show a different conformation. [RDKit distance geometry](https://www.rdkit.org/docs/RDKit_Book.html#conformer-generation)

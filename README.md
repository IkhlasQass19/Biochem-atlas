# BioChem Atlas AI

[2027 roadmap](ROADMAP.md)

BioChem Atlas compares measured molecular properties with model predictions. The explorer combines an RDKit and PyTorch modeling pipeline with a FastAPI service and a Next.js interface. A held-out aqueous-solubility benchmark lets readers compare a graph neural network with three baselines on the same molecules.

[Evaluation report](reports/BioChem-Atlas-Evaluation.pdf) · [Model comparison](#measured-cpu-benchmark) · [Dataset and split](docs/modeling.md#split-design) · [Run locally](#run-the-explorer)

Compare caffeine with theobromine. One ring nitrogen carries a methyl group in caffeine and a hydrogen in theobromine. The change is visible in the structural comparison, adds a hydrogen bond donor in theobromine, and gives the two molecules different graph representations. The explorer puts that calculation beside four solubility estimates, their uncertainty intervals and the paper reporting temperature-dependent measurements for both compounds.

## Demo preview

![BioChem Atlas research dashboard showing the compound library, dataset split and held-out model errors](docs/explorer.png)

Research dashboard with the compound library, ESOL split and held-out model comparison. [Desktop and mobile gallery](docs/screenshots.md).

## Run the explorer

Run from the repository root using Docker Compose 2.24+ on Linux x86-64.

```bash
docker compose up --build --wait
```

Open the [dashboard](http://localhost:3000) or [interactive API documentation](http://localhost:8000/docs). The first build downloads dependencies. Subsequent exploration uses ten curated PubChem molecules, two archived protein structures and the evaluated predictions included in the project. The default evidence mode needs no provider credentials. Europe PMC live search and an optional OpenAI-compatible LLM are configurable. For Python 3.12 and Node.js 22 instructions, see the [deployment guide](docs/deployment.md).

## Explore a comparison

| View | What you can inspect |
| --- | --- |
| Molecular comparison | Search by compound name, CID or SMILES. Switch between highlighted 2D structures and rotatable 3D conformers. Compare five RDKit descriptors and four logS estimates with calibration intervals. |
| Structural neighborhood | Rank the other catalog molecules by fingerprint Tanimoto similarity. Select a neighbor to open a new comparison. |
| Evidence and protein structures | Search reviewed sources or query Europe PMC. Ask a scoped question, inspect supporting passages and follow citations. Explore chain- and ligand-verified PDB records linked to UniProt. |
| Model evaluation | Inspect held-out errors, empirical coverage, interval width, applicability and the partition used for each catalog compound. |

RDKit calculates molecular weight and estimates logP from the represented structure. ESOL supplies experimentally reported aqueous-solubility labels. The graph network and classical regressors predict logS. A conformer generated from SMILES is illustrative. A PDB structure records coordinates fitted to experimental data for a particular sample. Neither a high fingerprint similarity nor co-crystal occupancy establishes an effect in a person.

## Measured CPU benchmark

The pinned MoleculeNet/Delaney CSV has 1,128 rows. Standardization and median aggregation of duplicate parents yielded 1,117 distinct structures. The common split contained **782 training, 112 validation, 112 calibration and 111 test molecules**. Acyclic compounds share a group. Equal ring scaffolds and fingerprint pairs with Tanimoto ≥ 0.85 stay together across every partition. The largest observed train–test Tanimoto was **0.824**. Remaining chemical similarity and distribution shift still affect interpretation.

| Model | Test MAE ↓ | Test RMSE ↓ | Test R² ↑ | 90% interval coverage | Mean interval width |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training mean | 2.061 | 2.628 | −0.374 | 83.8% | 7.562 |
| Ridge on five descriptors | 0.903 | 1.254 | 0.687 | 91.0% | 4.160 |
| Random Forest on Morgan fingerprints | 1.543 | 1.911 | 0.273 | 86.5% | 6.129 |
| Bond-aware graph network (GINE) | **0.708** | **0.886** | **0.844** | 93.7% | 3.506 |

Errors and widths are in log₁₀(mol/L). One log unit corresponds to a tenfold difference in molar concentration. The graph model had the smallest error on this seed and split. Its nominal 90% intervals covered 104 of 111 held-out structures. Coverage can change on other chemical families or assay conditions. Both caffeine and theobromine were in the calibration partition, so their displayed values serve as worked examples. The test table is the independent comparison.

![Held-out measured versus predicted aqueous solubility for ridge, random forest and graph network](reports/heldout-comparison.png)

The [one-page evaluation report](reports/BioChem-Atlas-Evaluation.pdf) summarizes the measured run. The [scientific evaluation](docs/modeling.md) explains the split, metrics and applicability flag. The [graph model card](docs/graph.md) describes atom and bond features, message passing, training decisions and early stopping. Full-precision reports are available for the [classical models](reports/classical.json) and [graph network](reports/graph.json).

## Reproduce the scientific pipeline

On Linux x86-64, start in the repository root with Python 3.12.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
make install

# Standardize the curated PubChem structures and write the table and audit log.
python -m atlas.ingest catalog runs/catalog-v1

# Verify the raw ESOL snapshot, then train in implementation order.
python scripts/fetch_esol.py
python -m atlas.training
python -m atlas.graph

# Freeze the evaluated predictions used in the dashboard and exercise the API.
python scripts/export_demo.py
python -m pytest
```

The fetcher checks the byte length and SHA-256 digest. Training records assignments, measured targets, test predictions, metrics and checkpoints locally. The release includes both fitted CPU checkpoints, aggregate reports and a hash-bound snapshot for ten curated molecules. By default the API serves the evaluated snapshot. Set `ATLAS_PREDICTION_MODE=live` in the Compose `.env` file to recompute each prediction on request. The API verifies the checkpoint digests before loading the models. To rebuild the parity figure, install Matplotlib 3.10 and run `python scripts/plot_benchmark.py`. DeepChem provides an independent CSVLoader check in a separate Python 3.11 environment. [Dataset provenance and DeepChem audit](docs/data.md)

After training, the following Python example returns a descriptor-based prediction for ethanol and a prediction interval from the graph model.

```python
from atlas.training import predict
from atlas.graph import predict_graph

ethanol = "CCO"
print(predict(ethanol)["models"]["descriptor_ridge"])
print(predict_graph(ethanol)["interval"])
```

## Project map

| Path | Responsibility |
| --- | --- |
| `atlas/chemistry.py`, `atlas/ingest.py` | Parent selection, stereochemistry, descriptors, fingerprints, record-level audit |
| `atlas/splits.py`, `atlas/training.py`, `atlas/graph.py` | Split construction and leakage checks, classical models, graph learning and calibration |
| `atlas/structures.py`, `atlas/biology.py` | Common-substructure highlighting, 3D conformers, coordinate and accession verification |
| `atlas/evidence.py`, `data/evidence.json` | Reviewed corpus, query vectors, PostgreSQL/pgvector search, Europe PMC, grounded explanations |
| `atlas/api.py`, `frontend/` | Validated FastAPI routes and interactive Next.js/TypeScript dashboard with 3Dmol.js |
| `configs/`, `reports/`, `tests/` | Versioned settings, measured results and Pytest regression tests |
| `compose.yaml`, `.github/workflows/` | Local services, automated validation, optional benchmark reproduction and image publication |

## Technical interview preparation

[50 technical interview questions](docs/technical-interview-questions.md) cover the architecture, chemistry and modeling choices, evidence retrieval, implementation tradeoffs, and production operations. Each section links to the relevant source files.

## Scientific scope and source terms

The project supports education and exploration of established molecules. The solubility models omit pH, temperature, polymorph and crystal packing. The applicability flag measures resemblance under one fingerprint representation. Individual predictions and their intervals have no clinical interpretation. An empty protein panel means that the small local collection has no curated entry for that molecule.

Each source retains its terms. In particular, Delaney's original supporting data are distributed under **CC BY-NC 4.0**. The download manifest attributes the original source and records the MoleculeNet transformation. The archive includes authored literature summaries, UniProt attribution and PDB depositor credits. [Data sources and licences](docs/data.md) · [Molecular chemistry](docs/chemistry.md) · [Protein evidence](docs/biology.md) · [Retrieval and generation](docs/evidence.md)

# Scientific evidence and retrieval

A graph prediction can differ between two molecules even when their fingerprints are similar. Investigating the difference requires distinguishing what was calculated, what the model learned, and what someone measured. The Comparison Explorer retrieves evidence for the selected molecules and keeps each statement attached to its source.

## Caffeine and theobromine

| Evidence | Question it answers | Source |
| --- | --- | --- |
| Structure record | Which methyl groups are recorded on the xanthine rings? Caffeine has methyl substituents at positions 1, 3 and 7. Theobromine has them at positions 3 and 7. | [PubChem 2519](https://pubchem.ncbi.nlm.nih.gov/compound/2519) · [PubChem 5429](https://pubchem.ncbi.nlm.nih.gov/compound/5429) |
| Measurement in a specified context | How did solubility change over the study's temperature range? Zhong and colleagues measured the methylxanthines chromatographically in water and other solvents. Their water measurements span 288.15–328.15 K at atmospheric pressure. | [Zhong et al. (2017)](https://doi.org/10.1021/acs.jced.7b00065) · [ThermoML data and experimental conditions](https://trc.nist.gov/ThermoML/10.1021/acs.jced.7b00065.html) |
| Other physical measurements | What else has been measured? Beri and colleagues studied properties such as density and viscosity in water and aqueous potassium chloride. Those endpoints differ from ESOL's log molar solubility. | [Europe PMC, PMID 30381165](https://europepmc.org/article/MED/30381165) |
| Model methodology | What is the basis for predicting aqueous solubility from a 2D structure? Delaney related measured logS to molecular descriptors. MoleculeNet compared computational approaches on this and other benchmark tasks. | [Delaney (2004)](https://doi.org/10.1021/ci034243x) · [Wu et al. (2018)](https://doi.org/10.1039/C7SC02664A) |

The full bundled corpus contains ten short structure notes and four paper summaries. Each note includes a stable identifier, evidence type, URL, attribution and rights information. The summaries use project-authored wording. See the original articles for study design and full results. [Corpus](../data/evidence.json) · [Source terms](data.md)

## Vector search on a CPU

Scope the corpus to the selected catalog molecules and general model methodology. For an explicit question, require an overlapping content term beyond the compound names before scoring. This overlap check reduces accidental matches from hash collisions. Index word unigrams and bigrams into 512 nonnegative hashed bins and normalize each vector to unit Euclidean length. Rank by the dot product between query and document vectors, which equals cosine similarity for unit vectors. Each embedded document combines its title, evidence note, evidence type and curated topic words. These lexical embeddings require no pretrained download.

The default uses NumPy for exact cosine search. PostgreSQL uses the pgvector cosine-distance operator on the same vectors, then converts distance to similarity with `1 − distance`. At fourteen stored documents a full exact scan is inexpensive. The index revision includes both a corpus hash and the feature configuration. Reindexing the same revision is idempotent. Query-time pair predictions and descriptors are freshly supplied by the API and ranked in memory. An inaccessible or stale database triggers a disclosed local fallback. [pgvector](https://github.com/pgvector/pgvector) · [scikit-learn HashingVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html)

```bash
# A running PostgreSQL database with the pgvector extension available is required.
export DATABASE_URL=postgresql://atlas:password@localhost:5432/atlas
export EVIDENCE_BACKEND=pgvector
python -m atlas.evidence index
```

The literature search can also query Europe PMC. It constructs an intersection of the selected compound names and fixed physicochemical search terms, then fetches up to eight records. User text ranks that bounded set locally. Live hits supply titles and article links. Generating factual claims from a title alone would hide the experimental context, so only reviewed notes and application-calculated results qualify for explanatory statements. Each returned hit carries its article-specific copyright notice. A timeout or an unavailable service produces a warning while local material remains searchable. [Europe PMC search API](https://europepmc.org/RestfulWebService) · [Copyright](https://europepmc.org/Copyright)

## Explanation modes

- **Extractive** operates offline. It assembles cited source passages. When a question asks for predicted solubility and experimental context, the planner pairs the computed model result with a paper reporting an experiment.
- **LLM evidence plan** uses a configured OpenAI-compatible chat endpoint. Set `LLM_BASE_URL` (including its API version path), `LLM_MODEL`, and optionally `LLM_API_KEY` in the API process. The endpoint receives the question and selected notes. It produces an ordered paragraph plan containing relation names and source IDs. The server validates every ID, relationship and evidence type. Only then does it render each scientific clause from the corresponding stored passage or server-supplied calculation, with an inline citation.
- **Abstention** produces an empty source and statement list when retrieval or a valid provider plan supplies no usable evidence. An invalid provider plan or unreachable endpoint triggers a disclosed extractive fallback.

The renderer permits a single cited observation, a descriptor followed by a prediction, or a prediction followed by an experimental observation. The latter juxtaposes sources about different conditions and cannot establish that a benchmark model reproduces the cited measurement. Exact matching to stored passages constrains unsupported text generation. Retrieval can still select a tangential source, miss synonyms or overlook conflicting studies. Search scores are similarities, not probabilities or uncertainty estimates. Source inclusion changes only when someone reviews a new passage and updates the corpus.

To verify PostgreSQL parity explicitly, point `ATLAS_TEST_DATABASE_URL` at a disposable database with pgvector and run `python -m pytest tests/test_evidence.py`. The integration test indexes twice and checks the relative ranking and scores against the NumPy backend. Provider tests cover citation selection, abstention, unsupported content and invalid evidence relationships with a mocked chat endpoint.

The integrated live query for caffeine and theobromine returned Europe PMC bibliographic records during verification. Availability and result order can change. Provider tests used a simulated OpenAI-compatible service.

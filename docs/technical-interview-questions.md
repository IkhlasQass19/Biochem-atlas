# BioChem Atlas technical interview questions

These 50 questions use BioChem Atlas to explore architecture, implementation tradeoffs, and production engineering. For each answer, trace the relevant code, explain the current choice, identify a failure mode, and describe when an alternative would be justified. Production scenarios ask for proposed changes rather than assuming those capabilities already exist.

## Architecture and service boundaries

Relevant code: [API](../atlas/api.py), [Next.js proxy](../frontend/app/api/%5B...path%5D/route.ts), [Compose services](../compose.yaml), and [deployment guide](deployment.md).

1. How does a caffeine–theobromine comparison travel from the React page through the Next.js proxy to FastAPI and back, and where would you measure latency to isolate a slow response?

2. What does the separate Next.js and FastAPI architecture gain over a single application server, and which deployment and failure modes does that separation introduce?

3. Why route browser API requests through a same-origin Next.js endpoint, and how does that choice affect authentication, CORS, network overhead, and exposure of the API origin?

4. How would you define the boundary between the curated catalog API and a future service that accepts arbitrary SMILES, given the current validation and snapshot lookup assumptions?

5. Why does the API default to evaluated prediction snapshots, and under what workload or product requirements would you choose live inference instead?

6. How do the prediction snapshot, evaluation reports, checkpoint digests, and split hash establish release consistency, and which forms of tampering or deployment error would these checks fail to detect?

7. What are the consequences of loading the catalog at module import and caching the release in each API process when catalog content or model artifacts change during a deployment?

8. How does Compose order database startup, evidence indexing, API availability, and dashboard startup, and how would you preserve those dependencies in a different deployment platform?

9. How would you version the API contract as prediction metadata and evidence response shapes evolve while older dashboard instances remain active?

10. Which data belongs in immutable release artifacts, PostgreSQL, process memory, or a future object store, and how would you choose a source of truth for each?

## Chemistry and machine learning tradeoffs

Relevant code: [standardization](../atlas/chemistry.py), [ingestion](../atlas/ingest.py), [splits](../atlas/splits.py), [classical training](../atlas/training.py), [graph model](../atlas/graph.py), and [modeling guide](modeling.md).

11. How do parent selection, charge handling, tautomer handling, and stereochemistry influence molecular identity, and which representation changes would require regenerating predictions and retraining models?

12. What are the tradeoffs of aggregating duplicate parent structures with the median measured logS when the underlying measurements may come from different experimental conditions?

13. Why group molecules by both scaffold and fingerprint similarity before splitting, and how can transitive closure create large components that distort the requested partition proportions?

14. How would you replace the quadratic similarity audit for a catalog of millions of molecules while quantifying the risk of missing a pair above the leakage threshold?

15. What separate roles do the training, validation, calibration, and test partitions serve, and how could repeated development against the test report undermine the comparison?

16. Why compare a training mean, descriptor ridge regression, fingerprint random forest, and a bond-aware GINE network, and what evidence would justify the graph model's additional operational cost?

17. How do the graph network's directed bond edges, message-passing depth, and pooling strategy affect permutation invariance, molecular-size information, and the interactions it can represent?

18. What assumptions support the finite-sample calibration interval, and how would scaffold shift or a new chemical family change the interpretation of nominal coverage?

19. Why is nearest-training Tanimoto similarity an applicability indicator rather than a reliable estimate of prediction error, and how should a production interface communicate that distinction?

20. How would you reproduce an evaluated run across machines while accounting for dataset bytes, dependency versions, random seeds, numerical libraries, split assignments, and checkpoint selection?

## Evidence retrieval and constrained generation

Relevant code: [retrieval and explanation planning](../atlas/evidence.py), [evidence corpus](../data/evidence.json), [retrieval tests](../tests/test_evidence.py), and [evidence guide](evidence.md).

21. Why use a 512-bin HashingVectorizer with unigrams and bigrams for the reviewed corpus, and what changes in corpus size or query behavior would justify semantic embeddings?

22. How does requiring overlapping content terms reduce accidental retrieval from hash collisions, and which valid questions could it reject because of synonyms or paraphrases?

23. How are NumPy dot-product rankings and pgvector cosine-distance rankings made comparable, and which edge cases would you include in parity tests?

24. How does the corpus revision bind evidence content to the vectorization configuration, and how would you migrate revisions without serving a partially populated index?

25. When PostgreSQL evidence retrieval falls back to local search, how would you preserve a useful user experience while making sustained database failure visible to operators?

26. Why does Europe PMC receive a bounded query built from catalog names and fixed search terms, and what retrieval flexibility is sacrificed by ranking user text locally?

27. Why exclude bibliographic matches from explanatory statements, and what ingestion and review process would be needed before article text could support generated explanations?

28. How does asking an LLM for relation names and source IDs, then rendering stored passages on the server, change the tradeoff between expressiveness and unsupported claims?

29. How would you test the evidence planner against prompt injection, unknown or duplicate IDs, malformed JSON, unsupported relations, and valid plans that still select irrelevant evidence?

30. How should the system distinguish abstention, an invalid provider plan, provider unavailability, and a successful extractive fallback in its API, interface, and monitoring?

## Implementation and performance

Relevant code: [API endpoints](../atlas/api.py), [molecular rendering](../atlas/structures.py), [protein verification](../atlas/biology.py), [React data hook](../frontend/components/data.ts), [3D viewer](../frontend/components/Viewer.tsx), and [proxy](../frontend/app/api/%5B...path%5D/route.ts).

31. How do Pydantic constraints and catalog membership checks divide input validation responsibilities, and what additional limits would arbitrary molecular structure input require?

32. What happens when synchronous chemistry calculations, database queries, and HTTP calls run inside FastAPI's synchronous routes under concurrent load, and how would you decide between more workers, asynchronous I/O, and background jobs?

33. Which operations in a comparison request are safe to cache, and how would cache keys incorporate molecular representation, comparison partner, model release, and evidence revision?

34. How would multiple Uvicorn workers change memory use, cache hit rates, checkpoint loading, and throughput for live graph inference?

35. What would happen if a deployment replaced a large checkpoint while a worker was verifying or loading it, and how would immutable artifact paths and atomic release activation address that risk?

36. How should the React data hook handle rapid molecule selection, request cancellation, stale responses, retries, and component unmounting, and which behavior deserves a browser regression test?

37. How would you evaluate the choice to manage dashboard navigation and selected molecules in component state instead of URL state when users need shareable comparisons and browser history?

38. How should the 3D viewer release rendering resources and handle changing coordinate URLs, failed script loads, or unavailable WebGL while preserving access to scientific data?

39. Which guarantees come from validating a protein structure's digest, chain, ligand, and accession mapping, and which biological conclusions remain unsupported by those checks?

40. How would you coordinate the Next.js proxy timeout with Europe PMC, LLM, database, and chemistry work so that slow requests do not consume resources after the client has given up?

## Production deployment and operations

Relevant code: [API image](../Dockerfile), [dashboard image](../frontend/Dockerfile), [Compose configuration](../compose.yaml), [CI workflow](../.github/workflows/ci.yml), [API tests](../tests/test_api.py), and [browser tests](../frontend/tests/explorer.spec.ts).

41. What changes would you require before exposing this loopback-bound demo publicly, including TLS termination, authentication, authorization, ingress configuration, and database isolation?

42. How would you protect CPU-intensive structure generation and optional provider calls from abuse while maintaining fair access through request limits, concurrency limits, quotas, and backpressure?

43. How would you manage and rotate database credentials and LLM API keys while keeping secrets out of frontend bundles, container images, logs, and evaluation artifacts?

44. Which trust boundaries arise from administrator-configured provider URLs and serialized model files, and how would you control outbound access and artifact provenance in production?

45. What should liveness, readiness, and startup probes each verify, given that the current health endpoint checks release data but does not exercise every optional dependency or rendering path?

46. Which metrics, structured logs, and distributed trace spans would distinguish API saturation, chemistry failures, stale evidence indexes, provider timeouts, fallback use, and frontend proxy errors?

47. How would you define availability and latency service objectives for snapshot comparisons versus live inference, then design load tests that expose cold starts and realistic concurrency limits?

48. How would you back up and restore PostgreSQL evidence data and versioned scientific artifacts, and how would you prove the restored service serves one consistent release within the required recovery time?

49. How would you roll out and roll back coordinated changes to the dashboard, API, corpus, and model artifacts while requests are in flight, including database migration compatibility?

50. Which release gates would you add to the existing unit, integration, build, and browser checks to address dependency vulnerabilities, artifact authenticity, scientific regression, source licensing, and reproducible container builds?

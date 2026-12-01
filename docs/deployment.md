# Running the research platform

## Local demo with Docker

From the repository root, use Docker with Compose 2.24 or later. The first build downloads Python and JavaScript packages. The API image uses Linux x86-64 CPU wheels.

```sh
docker compose up --build --wait
```

Open <http://localhost:3000> for the dashboard and <http://localhost:8000/docs> for the API. PostgreSQL stores the vector index in the `atlas-db` volume. A startup job indexes the bundled evidence before the API accepts queries. Next.js resolves its API origin inside the container and the browser uses same-origin requests. The default database credential is for this local demo. If setting `POSTGRES_PASSWORD`, use a long URL-safe token to keep its PostgreSQL connection URL valid. The Compose file binds the two published ports to the loopback interface.

The dashboard reads evaluated catalogue predictions from `data/demo_predictions.json` and aggregate scores from `reports/`. These small files ship with the source. Both evaluated CPU checkpoints ship under `artifacts/`. Set `ATLAS_PREDICTION_MODE=live` in `.env` to recompute the model estimates for each request. The API checks each checkpoint against the evaluated run before deserializing it. Restart the API after replacing a complete run. The native workflow below fetches the raw benchmark and regenerates the weights.

To configure generated explanations, copy `.env.example` to `.env` and set `LLM_BASE_URL`, `LLM_MODEL` and the provider's `LLM_API_KEY`. The API uses an OpenAI-compatible endpoint. Keep credentials in the API environment. Run `docker compose up -d` to apply changes. With these fields blank, the comparison uses evidence from the local archive.

```sh
docker compose logs index api
docker compose down
```

## Native CPU workflow

Run from this checkout with Python 3.12, Node.js 22, npm and Make. The training and export scripts resolve their inputs relative to the checkout. Linux x86-64 uses a transitive dependency constraint file captured from the CPU evaluation environment. On macOS, install the standard PyTorch wheel and the editable project with its test extra instead of the Linux installation target.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
make install
make test
make benchmark
python scripts/export_demo.py
make api
```

In another terminal, run `make web` from the same checkout. The native API uses local vector search by default. To use PostgreSQL, provision a database with pgvector, set `DATABASE_URL` and `EVIDENCE_BACKEND=pgvector`, then run `python -m atlas.evidence index`. The test suite accepts a separate `ATLAS_TEST_DATABASE_URL` for its pgvector integration test.

`make benchmark` verifies the dataset digest, trains the classical estimators and trains the graph network against the saved split. The commands write local reports and checkpoints. `scripts/export_demo.py` refreshes the catalogue snapshot from the fitted estimators. Keep checkpoints paired with their split and aggregate reports. Load only checkpoints you generated or otherwise trust, since joblib uses pickle.

## Continuous integration and release

Pull requests and pushes to the default development branches run Pytest against a PostgreSQL service, build Next.js, and boot the Compose stack. The stack smoke test covers the direct and proxied health routes, then runs Playwright against the deployed dashboard at desktop and mobile widths. The workflow's manual benchmark option uploads the reproducibility reports as a GitHub Actions artifact. Its publish option on the default branch builds the API and dashboard images for GHCR and tags them with the source commit. Package write permission applies only to the publish job.

The Compose stack is intended for local educational work. A hosted deployment needs its own TLS, service authentication, credential storage, backup policy and rate limits for remote data and provider calls.

[PyTorch CPU wheels](https://pytorch.org/get-started/previous-versions/) · [Compose startup dependencies](https://docs.docker.com/compose/how-tos/startup-order/) · [pgvector](https://github.com/pgvector/pgvector)

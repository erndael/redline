# redline

Suggests journals for a manuscript.

The repo holds two services:

- `services/model`: a small model service that turns text into embeddings (`all-MiniLM-L6-v2`).
- `services/api`: the api service. It queues each analysis, asks the model service for embeddings, ranks the journals and caches the embeddings.

Analyses go through a queue (Celery and Redis), with retries and backoff when the model service is down. Embeddings are cached in Redis. The API is tested without network, and CI runs ruff, mypy and pytest.

## Run

Requires Docker.

Start everything:

```bash
docker compose up --build --wait
```

Submit a manuscript:

```bash
curl -X POST localhost:8000/v1/analyses -H 'content-type: application/json' -d '{"title": "Tumour growth in mice", "abstract": "We study cancer progression in rodent models over twelve weeks."}'
```

Get the result, using the `id` from the previous answer:

```bash
curl localhost:8000/v1/analyses/<id>
```

API docs: http://localhost:8000/docs

Stop:

```bash
docker compose down
```

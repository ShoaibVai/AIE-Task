# Known Issues

- **KI-1 (Environment)**: The build host does not have `docker`, `postgresql`, `redis-server`, or `ollama` installed. Docker Compose files, Dockerfiles, PostgreSQL/pgvector migrations, and Ollama client code are implemented and unit-tested, while live container/Ollama/pgvector runtime checks require running on a host with Docker + Ollama.

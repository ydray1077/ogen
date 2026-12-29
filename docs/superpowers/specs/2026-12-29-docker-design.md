# Ogen in Docker

Status: approved by the user in conversation, 2026-12-29. Based on the course's Docker images, containers and compose lessons.

**Why:** run and test the whole app on one machine, from a clean state, without touching the live server.

**What:** an image per service (`agent` also runs the worker), a multi-stage image for the frontend, and one
`compose.yaml` with health checks and a volume. The database starts with staff and roles, and no students. CI builds
the images and starts the stack on every pull request.

**Where it differs from the lessons**
- PostgreSQL 16 with pgvector instead of `postgres:17`: the circular search needs it, and the live server runs 16.
- A local queue (ElasticMQ) instead of the live SQS queue: sharing it would mix test entries with live ones.
- Images are built locally, not pulled from Docker Hub. Pushing them comes with moving the live server.
- Only the website is published. The lessons publish every service on 127.0.0.1.

**Not included:** pushing to Docker Hub, replacing systemd on the live server.

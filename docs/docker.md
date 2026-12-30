# Ogen in Docker

The whole app on one machine. The live server does not use this yet: it still runs `deploy/deploy.sh`.

```text
        this machine, http://localhost:3000
                      |
                  frontend --> records --> db (records)
                      |          |  |
                      |          |  +----> queue --> worker --> records, Bedrock
                      v          v
                    agent --> knowledge --> db (knowledge), Bedrock
```

## Start

```bash
bash docker/make-env.sh                  # once: writes .env with random secrets
docker compose up -d --build --wait      # build, start, wait until everything is healthy
```

Open http://localhost:3000 and sign in with a demo account, such as `counselor@ogen.demo` / `demo1234`. The school is
empty: add students on the students page, or load 24 made-up ones:

```bash
docker compose exec records python seed.py --students
```

## Load the circulars

Action plans need them. This copies the live server's knowledge database (circulars, guides, school regulations). It
only reads from the server. Run it once, on an empty knowledge database:

```bash
ssh -i <key.pem> ubuntu@100.63.88.154 'pg_dump -Fc --data-only -d knowledge' > knowledge.dump
docker compose exec -T db pg_restore -U ogen -d knowledge --data-only --single-transaction < knowledge.dump
```

## AWS

`agent`, `worker` and `knowledge` call Bedrock with your own `~/.aws`, mounted read-only. Your user needs:

| For | Model |
|---|---|
| Assessments and plans | Claude Haiku 5.5, as on the live server (`PLAN_MODEL` in `.env` changes it) |
| Role suggestions | Claude Haiku 5.5 |
| Searching the circulars (action plans) | Cohere `embed-multilingual-v3` |

The course's AWS account blocks Sonnet and above. Without the Cohere model, action plans do not work.

The queue is a local stand-in for SQS, so local entries never reach the live queue. There is no SNS: no emails are sent.

## Names the records do not hold

The code replaces the names of students and staff before a file goes to Bedrock. It cannot know a nickname, a parent or
a therapist. A small open model on this machine finds those for the risk assessment. Turn it on with two lines in `.env`:

```bash
printf 'COMPOSE_PROFILES=names\nNAMES_URL=http://names:11434\n' >> .env
docker compose up -d --build --wait --wait-timeout 1800   # the first start downloads the model
```

It downloads 4.6 GB and keeps about 5.5 GB of memory while it runs, so the live server (t3.medium, 4 GB) cannot run it. When it is on and does not answer, no assessment is sent: the message
is tried again. Plans and role suggestions do not use it yet. To compare models: `services/agent/eval/run_names.py`.

## Work with it

```bash
docker compose ps
docker compose logs -f worker            # follow one service
docker compose exec db psql -U ogen -d records
docker compose up -d --build records     # after a code change in one service
docker compose down                      # stop; the data stays
docker compose down -v                   # stop and delete all the data
```

## Tests on a throwaway PostgreSQL

```bash
docker run -d --rm --name ogen-test-db -e POSTGRES_USER=ogen -e POSTGRES_PASSWORD=ogen -e POSTGRES_DB=test \
  -p 127.0.0.1:5433:5432 --tmpfs /var/lib/postgresql/data pgvector/pgvector:pg16
cd services/records && TEST_DATABASE_URL=postgresql+psycopg://ogen:ogen@localhost:5433/test uv run pytest -q
docker stop ogen-test-db
```

The same command works in `services/knowledge`. `services/agent` needs no database.

# Deploy

Everything runs on one EC2 instance in us-east-1. All resources are tagged `Project=ogen`, `Owner=yonathann`.

| Resource | Id |
|---|---|
| EC2 `yonathann-ogen` (t3.medium, Ubuntu 24.04, 20 GB gp3 encrypted, IMDSv2 only) | `i-047fa1c0cad68e290` |
| Elastic IP | `100.63.88.154` (`eipalloc-03140594c999d085d`) |
| Security group `yonathann-ogen-web` (80 and 22 open; 3000, 8001, 5432 closed) | `sg-0fd3594350e28c1e8` |
| IAM role + instance profile `yonathann-ogen-ec2` (SSM only for now; SQS, SNS, Bedrock come in later steps) | `arn:aws:iam::228281126655:role/yonathann-ogen-ec2` |
| SSH key pair | `Yonathann us-key` |

| SQS queue (visibility 180 s, DLQ after 3 receives) | `yonathann-ogen-assessments` → `yonathann-ogen-assessments-dlq` |
| SNS topic (email subscription, confirmed by the owner) | `yonathann-ogen-alerts` |
| Role policies | `bedrock-invoke` (3 models), `queue-and-alerts` (that queue, that topic) |

## Database

PostgreSQL 16 with pgvector **on the EC2**, not RDS. RDS refused to start because the course account's default VPC has subnets in one availability zone only and RDS needs two; adding subnets to a shared VPC was not an option. This is the spec's stated fallback. It runs in the `db` container; the databases `records` and `knowledge` live in the Docker volume `ogen_pgdata`. The databases from before Docker are still in the machine's own PostgreSQL, unused.

## On the server

- nginx :80 → frontend `127.0.0.1:3000` → records `127.0.0.1:8001`.
- Every service is a container: `compose.yaml` with `compose.server.yaml` on top. nginx stays outside Docker.
- Settings and secrets are in `/home/ubuntu/ogen/.env` (mode 600). They were generated on the server and are not in git.
- `docker compose ps`, `docker compose logs -f worker`. Never `docker compose down -v`: `-v` deletes the databases.

## Deploying

- **CD:** on every push to `main`, `.github/workflows/deploy.yml` builds the images, pushes them to `ghcr.io/ydray1077/ogen-*`, and runs `deploy.sh` over SSH. It needs the repo secrets `EC2_HOST` and `EC2_SSH_KEY`, and the server must be on.
- **By hand, or back to an older version:** `bash deploy/deploy.sh <commit>` on the server. The commit must have images: any commit on `main` since 2026-12-31. It changes the code, not the database.
- **If an image is missing**, the script stops before it changes anything and the running version stays up.

## Backup, and a new server

The images can be pulled anywhere. The data exists only on this server, so copy it out. On the server, in `/home/ubuntu/ogen`, and then
with `scp` to another machine:

```bash
docker compose exec -T db pg_dump -U ogen -Fc records > ~/backup/records.dump
docker compose exec -T db pg_dump -U ogen -Fc knowledge > ~/backup/knowledge.dump
```

On a new Ubuntu 24.04 instance with the IAM role above and a metadata hop limit of 2:

1. `QUEUE_URL=... SNS_TOPIC_ARN=... bash setup-server.sh`, then log out and in again.
2. With a backup: in `/home/ubuntu/ogen`, `docker compose up -d --wait db` and the two `pg_restore` lines in
   [docker-server.md](docker-server.md), step 5. Without one, the school starts empty.
3. `bash deploy/deploy.sh`

## Not yet

- HTTPS. Until it exists, `COOKIE_SECURE=false` and the session cookie travels in clear text.
- The demo accounts (password `demo1234`) are public, which is acceptable only because every record is fictitious.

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

PostgreSQL 16 with pgvector **on the EC2**, not RDS. RDS refused to start because the course account's default VPC has subnets in one availability zone only and RDS needs two; adding subnets to a shared VPC was not an option. This is the spec's stated fallback. Databases `records` and `knowledge` (pgvector enabled) belong to the `ubuntu` OS user and are reached over the local socket (peer auth, no password).

## On the server

- nginx :80 → frontend `127.0.0.1:3000` → records `127.0.0.1:8001`.
- systemd units `ogen-records`, `ogen-frontend` (`deploy/*.service`).
- Settings in `/etc/ogen/records.env` and `/etc/ogen/frontend.env` (mode 600). They were generated on the server by `deploy/setup-server.sh` and are not in git.

## Deploying

- **One-time:** `bash deploy/setup-server.sh` (already done).
- **Each deploy:** `bash deploy/deploy.sh <sha or branch>`. It pulls, installs, seeds, builds, restarts, and checks the health endpoints.
- **CD:** `.github/workflows/deploy.yml` runs `deploy.sh` over SSH on every push to `main`. It needs the repo secrets `EC2_HOST` and `EC2_SSH_KEY`.

## Not yet

- HTTPS. Until it exists, `COOKIE_SECURE=false` and the session cookie travels in clear text.
- The demo accounts (password `demo1234`) are public, which is acceptable only because every record is fictitious.

# Moving the live server to Docker

By hand, once, so every step is seen. Until it is done the live server runs `deploy/deploy.sh` (systemd), as before.
What Docker is and how to use it on a laptop: [docker.md](docker.md).

| File | What it is for |
|---|---|
| `.github/workflows/images.yml` | Builds the four images on every push to `main` and keeps them in GitHub's registry |
| `compose.yaml` | The whole app, on any machine |
| `compose.server.yaml` | What differs on the live server: the real SQS queue, SNS emails, and the server's IAM role instead of `~/.aws` |

nginx stays on the machine, outside Docker: it passes port 80 to `127.0.0.1:3000`, where the frontend container
listens, exactly as before.

## 1. The images

After the merge to `main`, the `images` workflow builds them. A new package in GitHub's registry starts private: open
each of the four (`ogen-records`, `ogen-knowledge`, `ogen-agent`, `ogen-frontend`) under *Packages* and set
*Package settings → Change visibility → Public*. There are no secrets in them.

## 2. Docker on the server

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
```

Log out and in again, so the group counts. Then `docker run --rm hello-world`.

## 3. The settings

In `/home/ubuntu/ogen`. The two `grep` lines copy settings from the old files without showing them.

```bash
bash docker/make-env.sh
grep -h -E '^(QUEUE_URL|SNS_TOPIC_ARN)=' /etc/ogen/records.env >> .env
grep -h '^LANGFUSE_' /etc/ogen/agent.env >> .env
cat >> .env <<'ENV'
COMPOSE_FILE=compose.yaml:compose.server.yaml
REGISTRY=ghcr.io/ydray1077/
TAG=latest
ENV
```

`docker compose config --services` must list six services, without `queue`. Then `docker compose pull`.

## 4. Can a container use the server's IAM role?

```bash
docker compose run --rm --no-deps knowledge python -c "import boto3; print(boto3.client('sts', region_name='us-east-1').get_caller_identity()['Arn'])"
```

It must print an address with `yonathann-ogen-ec2` in it. `Unable to locate credentials` means the server answers
metadata requests only from the machine itself, one network hop away, and a container is two hops away. In the EC2
console: *Actions → Instance settings → Modify instance metadata options → Metadata response hop limit: 2*. Keep IMDSv2
required. No restart is needed.

## 5. The switch

The site is down from the first line to the last one.

```bash
sudo systemctl disable --now ogen-frontend ogen-agent-worker ogen-agent ogen-knowledge ogen-records
mkdir -p ~/backup
pg_dump -Fc records > ~/backup/records.dump
pg_dump -Fc knowledge > ~/backup/knowledge.dump
docker compose up -d --wait db
docker compose exec -T db pg_restore -U ogen -d records --no-owner --exit-on-error < ~/backup/records.dump
docker compose exec -T db pg_restore -U ogen -d knowledge --no-owner --exit-on-error < ~/backup/knowledge.dump
docker compose up -d --wait
```

Restore into empty databases only, so before the other services start: they create their tables themselves.

Check: `docker compose ps`, then sign in at the site, see the students, build an action plan (Bedrock and the
circulars) and record an entry (the queue and the worker: `docker compose logs -f worker`).

## Going back

The old services and their database are untouched. Anything recorded since the switch stays in Docker only.

```bash
docker compose down
sudo systemctl enable --now ogen-records ogen-knowledge ogen-agent ogen-agent-worker ogen-frontend
```

## After the switch

- **Merge nothing to `main` until `deploy.sh` uses Compose.** The old script would start the old services again, and the
  old worker would take assessments from the same queue and look for them in the old database.
- Copy `~/backup` off the server. Images can be pulled again anywhere; the data exists only in the `pgdata` volume.
  Never run `docker compose down -v` there: `-v` deletes it.

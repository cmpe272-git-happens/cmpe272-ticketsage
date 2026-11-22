# Deploying TicketSage to AWS

One EC2 instance runs the same Docker Compose stack as local development, with real SQS
instead of LocalStack and Caddy serving the web app over HTTPS. Everything is created by
one CloudFormation stack, [`ticketsage.yaml`](ticketsage.yaml), in **us-west-2**.

```
Browser ──HTTPS──▶ Caddy (frontend container, ports 80/443)
                     ├─ /        static React build
                     └─ /api/*   ──▶ backend:8000 (FastAPI) ──▶ db (Postgres + pgvector)
                                        │
                     notification-worker ◀── SQS ticket-events ──▶ ticket-events-dlq
```

| Created by the stack | Notes |
|---|---|
| EC2 `t3.medium`, Amazon Linux 2023, 30 GB gp3 | Docker, Compose and git installed at first boot, 2 GB swap |
| Elastic IP | Fixed address, so the URL survives stop/start |
| Security group | 80 and 443 open; 22 only if you pass `SshCidr` |
| SQS `ticket-events` + `ticket-events-dlq` | Same settings as LocalStack: 30 s visibility, DLQ after 3 receives, DLQ keeps 14 days |
| IAM role on the instance | Only the two queues, the backup bucket and Session Manager. **No access keys anywhere** |
| S3 backup bucket | Private, encrypted, deletes backups after 14 days |

**Cost:** about $1 a day while the instance runs (t3.medium about $0.04/hour, plus disk and the public IP). SQS and S3 stay within pennies. Stop the instance between rehearsals to pay only for disk and the IP (about $0.20 a day).

## 1. Create the stack (once, about 5 minutes)

Who: someone with IAM permissions (the account admin), because the stack creates an IAM role.

1. Sign in to the AWS console, switch the region to **US West (Oregon) us-west-2**, and open **CloudShell** (the `>_` icon in the top bar). CloudShell uses your console login, so no access keys are needed.
2. In CloudShell:

   ```bash
   git clone https://github.com/cmpe272-git-happens/cmpe272-ticketsage.git
   cd cmpe272-ticketsage

   aws cloudformation deploy \
     --region us-west-2 \
     --stack-name ticketsage \
     --template-file infra/aws/ticketsage.yaml \
     --capabilities CAPABILITY_IAM

   aws cloudformation describe-stacks --region us-west-2 --stack-name ticketsage \
     --query "Stacks[0].Outputs" --output table
   ```

   Optional parameters (add `--parameter-overrides Key=Value ...`): `InstanceType=t3.large`, `SshCidr=<your-ip>/32` and `KeyName=<key-pair>` if you want SSH instead of Session Manager.

3. Note the outputs: `PublicIp`, `SiteAddress` (e.g. `54-12-34-56.sslip.io`), `AppUrl`, `InstanceId` and `BackupBucket`.

## 2. Start the app on the instance (first deploy)

1. Open a shell on the instance: EC2 console → Instances → `ticketsage` → **Connect** → **Session Manager** → Connect. (Or SSH as `ec2-user` if you opened port 22.) Then switch user and check Docker is ready:

   ```bash
   sudo su - ec2-user
   ls /var/run/ticketsage-ready && docker compose version   # wait a minute after launch if missing
   ```

2. Clone the repo and create `.env`:

   ```bash
   git clone https://github.com/cmpe272-git-happens/cmpe272-ticketsage.git
   cd cmpe272-ticketsage
   cp .env.example .env
   ```

3. Edit `.env` (`nano .env`) and set at least:

   | Variable | Value |
   |---|---|
   | `SITE_ADDRESS` | the `SiteAddress` output, e.g. `54-12-34-56.sslip.io` (add this line) |
   | `CORS_ORIGINS` | `https://` + the same hostname |
   | `JWT_SECRET` | a long random string: `openssl rand -hex 32` |
   | `POSTGRES_PASSWORD` | a random password, and the same one inside `DATABASE_URL` |
   | `ANTHROPIC_API_KEY` | the demo key (#3), when the AI features land |
   | `VITE_USE_MOCK_API` | keep `true` until the backend's login and ticket endpoints exist (#13) |

   Leave `SQS_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` as they are: the AWS override blanks them, so the app uses real SQS through the instance role.

4. Build and start (the first build takes 5 to 10 minutes):

   ```bash
   docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml up -d --build
   docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml ps
   ```

   Tip: `alias dc='docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml'` (add it to `~/.bashrc`).

5. Load the knowledge base (once, and again when `kb/` changes):

   ```bash
   dc exec backend python -m app.kb.ingest --create-tables --prune
   ```

6. Open the `AppUrl` output. The API is at `<AppUrl>/api/health` and Swagger at `<AppUrl>/api/docs`.

### Check the event pipeline on AWS

```bash
dc exec backend python -c "from app.events import publish; print(publish('TicketCreated', {'ticket_id': 1, 'actor_id': 4, 'data': {'title': 'AWS smoke test', 'requester_id': 4}}))"
dc logs --tail 5 notification-worker          # "Handled TicketCreated ... 1 notification(s)"
dc exec db psql -U ticketsage -d ticketsage -c "select user_id, message from notifications order by id desc limit 3"
```

## 3. Updating to the latest `main`

```bash
cd ~/cmpe272-ticketsage
git pull
dc up -d --build
```

The GitHub Actions deploy on merge (#35) will run these same steps.

## 4. Nightly database backup

```bash
crontab -e
# add (03:00 UTC every night; use your BackupBucket output):
0 3 * * * /home/ec2-user/cmpe272-ticketsage/infra/aws/backup-db.sh <BackupBucket> >> /home/ec2-user/backup.log 2>&1
```

Run `infra/aws/backup-db.sh <BackupBucket>` once by hand to check it. Restore with
`aws s3 cp s3://<BackupBucket>/<file> - | gunzip | dc exec -T db psql -U ticketsage -d ticketsage`.

## Stopping, starting and deleting

| What | How |
|---|---|
| Pause between rehearsals | `aws ec2 stop-instances --region us-west-2 --instance-ids <InstanceId>` (`start-instances` to resume; the stack comes back up by itself) |
| Delete everything after the course | Empty the backup bucket, then `aws cloudformation delete-stack --region us-west-2 --stack-name ticketsage` |

## Troubleshooting

- **The site has no HTTPS certificate:** Caddy needs ports 80 and 443 open and the hostname to resolve to the instance. Check `dc logs frontend`. If sslip.io hits a Let's Encrypt limit, use `<ip-with-dashes>.nip.io` as `SITE_ADDRESS` (and in `CORS_ORIGINS`), then `dc up -d frontend`. `SITE_ADDRESS=:80` serves plain HTTP, but the mock API needs HTTPS, so the login page won't work on plain HTTP while `VITE_USE_MOCK_API=true`.
- **Workers can't reach SQS (`NoCredentialsError`):** the containers read the role's credentials through the instance metadata service. The stack sets the hop limit to 2 for that; check with `aws ec2 describe-instances --instance-ids <InstanceId> --query "Reservations[0].Instances[0].MetadataOptions"`.
- **The build runs out of memory:** the stack adds 2 GB swap. If it still fails, redeploy with `InstanceType=t3.large`.

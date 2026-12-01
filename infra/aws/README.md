# Deploying TicketSage to AWS

One EC2 instance runs the same Docker Compose stack as local development, with real SQS
instead of LocalStack (with SNS fanning events out to each worker's queue) and Caddy serving
the web app over HTTPS. Everything is created by
one CloudFormation stack, [`ticketsage.yaml`](ticketsage.yaml), in **us-west-2**.

```
Browser ──HTTPS──▶ Caddy (frontend container, ports 80/443)
                     ├─ /        static React build
                     └─ /api/*   ──▶ backend:8000 (FastAPI) ──▶ db (Postgres + pgvector)
                                        │
                     backend ──▶ SNS ticket-events ──┬──▶ SQS ticket-events ──▶ notification-worker
                                                     └──▶ SQS ai-events     ──▶ ai-worker (#41)
                     (each queue has a -dlq dead-letter queue)
```

| Created by the stack | Notes |
|---|---|
| EC2 `m7i-flex.large` (2 vCPU, 8 GiB), Amazon Linux 2023, 30 GB gp3 | Docker, Compose and git installed at first boot, 2 GB swap. Free Tier eligible, which accounts on the AWS **Free plan** require (t3.medium is rejected there) |
| Elastic IP | Fixed address, so the URL survives stop/start |
| Security group | 80 and 443 open; 22 only if you pass `SshCidr` |
| SNS topic `ticket-events` | The backend publishes each event once; SNS copies it to both queues (raw message delivery). `ai-events` only gets `TicketCreated` and `TicketResolved` |
| SQS `ticket-events`, `ai-events` and their `-dlq` queues | Same settings as LocalStack: 30 s visibility, DLQ after 3 receives, DLQ keeps 14 days |
| IAM role on the instance | Only publishing to the topic, the queues, the backup bucket and Session Manager. **No access keys anywhere** |
| S3 backup bucket | Private, encrypted, deletes backups after 14 days |

**Cost:** on the Free plan, usage comes out of the account's free credits. On a paid plan, m7i-flex.large is about $0.10/hour (about $2.50 a day) plus disk and the public IP; pass `InstanceType=t3.medium` there to halve it. SQS and S3 stay within pennies. Stop the instance between rehearsals to pay only for disk and the IP (about $0.20 a day).

## 1. Create the stack (once, about 5 minutes)

Who: someone with IAM permissions (the account admin), because the stack creates an IAM role.

1. Sign in to the AWS console, switch the region to **US West (Oregon) us-west-2**, and open **CloudShell** (the `>_` icon in the top bar). CloudShell uses your console login, so no access keys are needed.
2. In CloudShell:

   ```bash
   # The repo is private, so CloudShell can't clone it without credentials. Download
   # infra/aws/ticketsage.yaml from GitHub ("Download raw file") and upload it with
   # CloudShell's Actions → Upload file; it lands in the home folder.
   aws cloudformation deploy \
     --region us-west-2 \
     --stack-name ticketsage \
     --template-file ticketsage.yaml \
     --capabilities CAPABILITY_IAM

   aws cloudformation describe-stacks --region us-west-2 --stack-name ticketsage \
     --query "Stacks[0].Outputs" --output table
   ```

   Optional parameters (add `--parameter-overrides Key=Value ...`): `InstanceType=c7i-flex.large` (or `t3.medium` / `t3.large` on a paid plan), `SshCidr=<your-ip>/32` and `KeyName=<key-pair>` if you want SSH instead of Session Manager.

3. Note the outputs: `PublicIp`, `SiteAddress` (e.g. `54-12-34-56.sslip.io`), `AppUrl`, `InstanceId` and `BackupBucket`.

## 2. Start the app on the instance (first deploy)

1. Open a shell on the instance: EC2 console → Instances → `ticketsage` → **Connect** → **Session Manager** → Connect. (Or SSH as `ec2-user` if you opened port 22.) Then switch user and check Docker is ready:

   ```bash
   sudo su - ec2-user
   ls /var/run/ticketsage-ready && docker compose version   # wait a minute after launch if missing
   ```

2. The repo is private, so give the instance a **read-only deploy key** (also used by the deploy workflow, #35):

   ```bash
   ssh-keygen -t ed25519 -N "" -C ticketsage-ec2 -f ~/.ssh/id_ed25519
   cat ~/.ssh/id_ed25519.pub
   ```

   Add the printed public key on GitHub: repo **Settings → Deploy keys → Add deploy key**, title `ticketsage-ec2`, leave "Allow write access" unchecked. If GitHub says "Deploy keys are disabled for this repository", an organization owner first enables them under **Organization settings → Member privileges → Deploy keys**. Then clone over SSH and create `.env`:

   ```bash
   ssh-keyscan github.com >> ~/.ssh/known_hosts
   git clone git@github.com:cmpe272-git-happens/cmpe272-ticketsage.git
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
   | `SNS_TOPIC_ARN` | the stack's `TopicArn` output (add this line). Without it, events go straight to the `ticket-events` queue and the AI worker gets nothing |
   | `ANTHROPIC_API_KEY` | the demo key (#3), when the AI features land |
   | `VITE_USE_MOCK_API` | `false`, so the site uses the real backend (the default since the API landed in #129 to #134) |

   Leave `SQS_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` as they are: the AWS override blanks them, so the app uses real SQS through the instance role.

4. Build and start (the first build takes 5 to 10 minutes):

   ```bash
   docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml up -d --build
   docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml ps
   ```

   The later steps use a `dc` shortcut for that long command. Add it once, then reload the shell (until you do, `dc` runs the unrelated system calculator of the same name):

   ```bash
   echo "alias dc='docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml'" >> ~/.bashrc
   source ~/.bashrc
   ```

   A Session Manager tab can time out during the first build. To keep the build running if it does, start it with `nohup <the up command> > ~/build.log 2>&1 &` and follow it with `tail -f ~/build.log`.

5. Load the knowledge base (once, and again when `kb/` changes):

   ```bash
   dc exec backend python -m app.kb.ingest --create-tables --prune
   ```

6. Load the demo personas and tickets (see [Load demo data](../../README.md#load-demo-data) for the accounts):

   ```bash
   dc exec backend python seed.py --demo
   ```

   Right before a demo or rehearsal, run `dc exec backend python seed.py --demo --reset` to rebuild the demo tickets so their SLA timers start fresh.

7. Open the `AppUrl` output. The API is at `<AppUrl>/api/health` and Swagger at `<AppUrl>/api/docs`.

### Check the event pipeline on AWS

```bash
dc exec backend python -c "from app.events import publish; print(publish('TicketCreated', {'ticket_id': 1, 'actor_id': 4, 'data': {'title': 'AWS smoke test', 'requester_id': 4}}))"
dc logs --tail 5 notification-worker          # "Handled TicketCreated ... 1 notification(s)"
dc exec db psql -U ticketsage -d ticketsage -c "select user_id, message from notifications order by id desc limit 3"
```

## 3. Updating the stack (when `ticketsage.yaml` changes)

Needed once for the SNS fan-out (topic, `ai-events` queues, subscriptions, IAM) and once for the GitHub Actions deploy role (section 4). It adds and updates resources in place: the instance, its disk and the Elastic IP are **not** replaced.

1. Back up the database first: `infra/aws/backup-db.sh <BackupBucket>` (on the instance).
2. In CloudShell, upload the new `ticketsage.yaml` and run the same command as step 1 above. Check the change set first if you like:
   ```bash
   aws cloudformation deploy --region us-west-2 --stack-name ticketsage \
     --template-file ticketsage.yaml --capabilities CAPABILITY_IAM
   aws cloudformation describe-stacks --region us-west-2 --stack-name ticketsage \
     --query "Stacks[0].Outputs[?OutputKey=='TopicArn'].OutputValue" --output text
   ```
   If the update fails, CloudFormation rolls back and the old setup keeps running.
3. On the instance, add `SNS_TOPIC_ARN=<TopicArn>` to `.env`, then `git pull` and `dc up -d --build` (next section).
4. Check the fan-out: publish a test event (see "Check the event pipeline on AWS" above), then `dc logs --tail 5 notification-worker`; and look at the AI queue with `aws sqs get-queue-attributes --queue-url <AiQueueUrl> --attribute-names ApproximateNumberOfMessages` (1 until the AI worker reads it).

## 4. Updating to the latest `main`

### Automatically, on every merge (GitHub Actions)

After CI passes on `main`, [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml) signs in to AWS with GitHub's OIDC token (no stored keys) and runs [`deploy.sh`](deploy.sh) on the instance through Session Manager, then checks `<AppUrl>/api/health`. The role it uses, `GitHubDeployRole`, is trusted only for this repository's `main` branch and can only send commands to this instance. Each run's output is in the **Actions** tab (workflow "Deploy"); **Run workflow** there redeploys `main` by hand.

Set it up once (someone with IAM permissions):

1. Update the stack as in section 3 (the same command; it adds `GitHubDeployRole` and the GitHub OIDC provider). If the account already has a GitHub OIDC provider (`aws iam list-open-id-connect-providers` lists `token.actions.githubusercontent.com`), add `--parameter-overrides CreateGitHubOidcProvider=false`.
2. Read the outputs:
   ```bash
   aws cloudformation describe-stacks --region us-west-2 --stack-name ticketsage \
     --query "Stacks[0].Outputs[?contains('DeployRoleArn InstanceId AppUrl', OutputKey)]" --output table
   ```
3. On GitHub: **Settings → Secrets and variables → Actions → Variables → New repository variable**, three times:

   | Variable | Value |
   |---|---|
   | `AWS_DEPLOY_ROLE_ARN` | the `DeployRoleArn` output |
   | `EC2_INSTANCE_ID` | the `InstanceId` output |
   | `APP_URL` | the `AppUrl` output, e.g. `https://54-12-34-56.sslip.io` (or the custom domain, see below) |

   These aren't secrets: without GitHub's signed token for `main`, the role ARN is useless. Until they're set, the workflow skips with a notice instead of failing.
4. **Actions → Deploy → Run workflow** (branch `main`) to check it end to end.

What `deploy.sh` does, as `ec2-user`:

1. Fast-forwards `~/cmpe272-ticketsage` to the commit CI checked. It refuses a commit that isn't on `main`, never goes back to an older commit, and never discards edits made on the server (the fast-forward fails instead and nothing changes).
2. `docker compose … up -d --build --remove-orphans` (the `dc` command). The build log goes to `~/deploy-logs/`; only its end is printed if the build fails. Services that didn't change keep running.
3. Waits up to 5 minutes for the backend to be healthy, and prints its logs if it isn't.
4. `python seed.py`, which creates any new tables and only adds missing base data. It doesn't run `alembic upgrade head`: the AWS database was built with `create_all` and has no `alembic_version`, so Alembic would try to create existing tables. A change that adds a **column** to an existing table needs a manual step until the database is stamped (`alembic stamp <revision>`) and moved to Alembic.
5. Re-ingests the knowledge base if `kb/` changed.
6. Prunes dangling Docker images so old builds don't fill the 30 GB disk.

### By hand

From a Session Manager shell (`sudo su - ec2-user`):

```bash
~/cmpe272-ticketsage/infra/aws/deploy.sh          # latest main
~/cmpe272-ticketsage/infra/aws/deploy.sh <commit> # a specific commit on main
```

Or the two plain steps: `cd ~/cmpe272-ticketsage && git pull && dc up -d --build`.

## 5. Nightly database backup

```bash
crontab -e
# add (03:00 UTC every night; use your BackupBucket output):
0 3 * * * /home/ec2-user/cmpe272-ticketsage/infra/aws/backup-db.sh <BackupBucket> >> /home/ec2-user/backup.log 2>&1
```

Run `infra/aws/backup-db.sh <BackupBucket>` once by hand to check it. Restore with
`aws s3 cp s3://<BackupBucket>/<file> - | gunzip | dc exec -T db psql -U ticketsage -d ticketsage`.

## 6. Custom domain (optional)

The live demo is also served at `https://ticketsage.duckdns.org` (#205). Any name works as long as it resolves to the Elastic IP:

1. Point the name at the IP. On [DuckDNS](https://www.duckdns.org): add a subdomain, type the Elastic IP into **current ip** (not the auto-detected one) and click **update ip**. The Elastic IP doesn't change, so no update client is needed. Check with `nslookup <name> 8.8.8.8` before going on, or Caddy's certificate request fails.
2. On the instance, list both names, comma-separated. `frontend/Caddyfile` uses `SITE_ADDRESS` as its site address, so Caddy gets a certificate for each, and the backend splits `CORS_ORIGINS` on commas:

   ```bash
   cd ~/cmpe272-ticketsage && cp .env .env.bak-$(date +%F)
   sed -i 's|^SITE_ADDRESS=.*|SITE_ADDRESS=ticketsage.duckdns.org, 32-184-89-75.sslip.io|' .env
   sed -i 's|^CORS_ORIGINS=.*|CORS_ORIGINS=https://ticketsage.duckdns.org,https://32-184-89-75.sslip.io|' .env
   dc up -d frontend backend && dc logs --tail 30 frontend
   ```
3. Set the `APP_URL` repository variable to the new URL, so the deploy workflow's health check uses it.

To roll back, restore `.env.bak-<date>` and run `dc up -d frontend backend`.

## Stopping, starting and deleting

| What | How |
|---|---|
| Pause between rehearsals | `aws ec2 stop-instances --region us-west-2 --instance-ids <InstanceId>` (`start-instances` to resume; the stack comes back up by itself) |
| Delete everything after the course | Empty the backup bucket, then `aws cloudformation delete-stack --region us-west-2 --stack-name ticketsage` |

## Troubleshooting

- **The Deploy workflow fails at "Sign in to AWS" (`Not authorized to perform sts:AssumeRoleWithWebIdentity`):** the stack update (section 4, step 1) hasn't run, the variable has the wrong role ARN, or the run isn't on `main`. To see the exact identity GitHub sent, run `aws cloudtrail lookup-events --region us-west-2 --lookup-attributes AttributeKey=EventName,AttributeValue=AssumeRoleWithWebIdentity --max-results 3 --query 'Events[].CloudTrailEvent' --output text | jq -r .userIdentity.userName`. The role trusts `repo:<owner>/<name>:ref:refs/heads/main` and `repo:<owner>@<ownerId>/<name>@<repoId>:ref:refs/heads/main` (the `GitHubOwnerId` and `GitHubRepoId` parameters); if GitHub sends another form, add it there. **At "Run deploy.sh" with `InvalidInstanceId`:** the instance is stopped or its SSM agent is offline; start it and wait a minute.

- **The site has no HTTPS certificate:** Caddy needs ports 80 and 443 open and the hostname to resolve to the instance. Check `dc logs frontend`. If sslip.io hits a Let's Encrypt limit, use `<ip-with-dashes>.nip.io` as `SITE_ADDRESS` (and in `CORS_ORIGINS`), then `dc up -d frontend`. `SITE_ADDRESS=:80` serves plain HTTP (then use `http://` in `CORS_ORIGINS`). The mock API needs HTTPS, so leave `VITE_USE_MOCK_API=false` on plain HTTP.
- **Workers can't reach SQS (`NoCredentialsError`):** the containers read the role's credentials through the instance metadata service. The stack sets the hop limit to 2 for that; check with `aws ec2 describe-instances --instance-ids <InstanceId> --query "Reservations[0].Instances[0].MetadataOptions"`.
- **The build runs out of memory:** the stack adds 2 GB swap. If it still fails, use `m7i-flex.large` (8 GiB, the default) or `t3.large` on a paid plan.
- **`The specified instance type is not eligible for Free Tier`:** the account is on the Free plan; use `m7i-flex.large` or `c7i-flex.large`. A failed first create leaves the stack in `ROLLBACK_COMPLETE`; delete it (`aws cloudformation delete-stack ...`) before deploying again.

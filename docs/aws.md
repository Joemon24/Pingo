# AWS: private access to one Compose host

This is a single-instance development deployment in **ap-south-1 only**.
Terraform is prepared locally; no AWS resources have been created or tested by
this work. Every command involving AWS, plan, apply, output or destroy below is
for the operator to run, not a recorded execution by the assistant.

The `terraform` branch starts at `c71aec1`, the merged Kubernetes PR #5. The
Kubernetes configuration is retained but is not used by this deployment.

## Architecture

```mermaid
flowchart LR
  Laptop[Operator laptop] -->|IAM-authenticated tunnel| SSM[SSM in ap-south-1]
  EC2[AL2023 t3.micro] -->|outbound HTTPS through IGW| SSM
  EC2 -->|outbound HTTPS through IGW| Providers[GHCR, packages, Gmail and Groq]
  SSM -->|existing agent channel| Web[127.0.0.1:8000]
  Web --> App[Web container]
  App --> PG[(PostgreSQL container)]
  Poller[One poller container] --> PG
```

| Resource | Configuration and reason |
| --- | --- |
| VPC | `10.20.0.0/16`; Amazon DNS support enabled |
| Public subnet | `10.20.1.0/24`; explicit public route-table association |
| Public routes | VPC-local route for internal communication; `0.0.0.0/0` to the internet gateway for outbound access |
| Private subnet | `10.20.2.0/24`; explicit private route-table association; VPC-local route only, no internet default route |
| EC2 | One public-addressed `t3.micro`, latest standard AL2023 x86-64 AMI from the public SSM parameter data source |
| Security group | No inbound rules; only TCP 443 outbound to IPv4 destinations |
| Storage | 20 GiB encrypted gp3 root disk; Docker database volume and 2 GiB swap share this disk |
| IAM | EC2 instance profile with `AmazonSSMManagedInstanceCore`; no static AWS access keys, SSH key pair or administrator policy |
| Metadata | IMDSv2 required; response hop limit 1; metadata tags disabled |

The private subnet is currently unused; PostgreSQL runs on the EC2 host through
Docker, not in that subnet. No NAT Gateway, VPC endpoints, RDS, load balancer,
Elastic IP or separate KMS key is created. A future RDS subnet group would need
additional subnet planning; this is not an RDS deployment.

A public address enables outbound access without a NAT Gateway. It does not
provide a public application endpoint: the security group denies inbound
connections, and the only published application port binds to host loopback.
SGs are stateful, so replies to allowed outbound HTTPS do not need inbound rules.
Amazon-provided DNS has special SG handling; the HTTPS restriction is not a DNS
firewall. The internet gateway itself does not bypass the security group.

The instance agent initiates SSM's HTTPS connection. Administration and app
access use that channel, not SSH. The operator also needs permission to start
sessions; attaching an instance role does not grant the operator access.

## Files and state

`versions.tf` pins Terraform 1.17.3 and AWS provider 6.75.0. The committed
`.terraform.lock.hcl` contains signed-package checksums for macOS ARM64 and
Linux AMD64. `network.tf`, `iam.tf` and `compute.tf` describe the resources;
Terraform loads all `.tf` files together. Inputs only control the non-secret
name prefix, a Mumbai AZ override, and 1 or 2 GiB swap.

The AMI reference is
`/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64`.
Its real AMI ID and available AZs are resolved only when the operator runs plan;
fmt/validate do not prove availability, IAM permissions or Free plan eligibility.
Changing the resolved AMI or user data can **replace EC2 and delete its root
disk/database**. Always review replacement actions before applying a new plan.

State is local initially. Ignore `.terraform/`, state/backup files, tfvars and
saved plans; commit the provider lockfile. State still contains infrastructure
metadata and user data, so keep it private even though the configuration passes
no application secrets to Terraform. `sensitive=true` would only hide output,
not keep a supplied secret out of state. There are no app-secret variables or
decrypted private-parameter data sources here.

A later remote backend can add shared storage, encryption, version history and
locking, at the cost of backend permissions, setup and storage charges. No
remote backend or backend bucket is created in this phase.

## Local checks already permitted

From the repository root, using the checksum-verified local CLI:

```sh
export TF_BIN="$PWD/terraform-tools.tmp/terraform"
export TF_CLI_CONFIG_FILE=/dev/null
"$TF_BIN" -chdir=terraform init -backend=false -input=false
"$TF_BIN" -chdir=terraform providers lock -platform=darwin_arm64 -platform=linux_amd64
"$TF_BIN" -chdir=terraform fmt -check -recursive
"$TF_BIN" -chdir=terraform validate
bash -n terraform/user-data.sh.tftpl
```

The CLI archive was Terraform 1.17.3 for darwin_arm64, SHA-256
`1ec818694f4905a016f34daf131ea6e8a058d1c8fb031eca3b63a19d1f22d184`.
It was downloaded into ignored `terraform-tools.tmp/`, not installed globally.
The CLI configuration override avoids loading a personal Terraform CLI config;
no AWS CLI command or AWS credentials file is needed for these checks.

## Operator only: review and create infrastructure

First check the AWS console for the correct account, active Free plan/credits,
expiry, Mumbai availability and instance/AMI eligibility. Use a limited IAM
deployment role or temporary SSO session, never root keys. Configure that access
privately outside this repository and outside chat. Required permissions include
the declared EC2/network/IAM operations, constrained PassRole, and reads of the
public AMI parameter. Those account permissions have not been tested.

Confirm `terraform/` contains no secret tfvars and select only non-secret input
overrides if needed. Run these commands personally:

```sh
umask 077
export TF_BIN="$PWD/terraform-tools.tmp/terraform"
export TF_CLI_CONFIG_FILE=/dev/null
# Operator initialization includes the local backend; the assistant used -backend=false only.
"$TF_BIN" -chdir=terraform init
"$TF_BIN" -chdir=terraform plan -out=review.tfplan
"$TF_BIN" -chdir=terraform show -no-color review.tfplan
# Only after reviewing the actions, region, replacement risks and cost:
"$TF_BIN" -chdir=terraform apply review.tfplan
INSTANCE_ID=$("$TF_BIN" -chdir=terraform output -raw instance_id)
SG_ID=$("$TF_BIN" -chdir=terraform output -raw security_group_id)
```

Do not send credentials, full state, saved plans or registry-login files to chat.
The initial deployment must create only the declared network, IAM profile and
single EC2 instance; no NAT Gateway or inbound SSH/application rule is expected.

## Operator only: prepare Pingo over SSM

Use Session Manager in the AWS console, or the following laptop command with
the AWS CLI and Session Manager plugin already installed:

```sh
aws ssm start-session --region ap-south-1 --target "$INSTANCE_ID"
```

If the instance is not listed as a managed node, check its running state, role,
agent, DNS, public address, public default route and outbound 443 in the console.
Do not open SSH as an automatic workaround. SSM availability is UNVERIFIED until
the operator connects.

Inside the SSM shell, check bootstrap before deployment:

```sh
sudo cloud-init status --wait
sudo systemctl is-active docker amazon-ssm-agent
sudo docker compose version
free -h
swapon --show
df -h /
```

User data installs Docker/git, checksum-verifies Compose 5.8.1, enables SSM and
Docker, bounds Docker logs, and persists swap in `/etc/fstab`. It neither pulls a
private image nor writes application credentials. Bootstrap execution is
UNVERIFIED; successful Terraform validation does not prove it runs on AL2023.

After the operator has pushed this branch, continue as `ec2-user`. Do not clone
into an existing nonempty deployment directory:

```sh
sudo -iu ec2-user
git clone --branch terraform --single-branch https://github.com/Joemon24/Pingo.git /opt/pingo
cd /opt/pingo
git rev-parse HEAD
umask 077
test -f .env || cp terraform/runtime.env.example .env
chmod 600 .env
vi .env
```

Privately fill the Google/Groq/reviewer fields. Generate a database password in
the instance terminal, not chat, without displaying it:

```sh
set +x
database_password=$(openssl rand -hex 24)
sed -i '/^POSTGRES_PASSWORD=/d' .env
printf 'POSTGRES_PASSWORD=%s\n' "$database_password" >> .env
unset database_password
```

Run that password-generation block only for a **new** database volume. Changing
the env value does not change an existing PostgreSQL role password. Never commit
the filled env file, upload it as an artifact, or print resolved Compose config.

### Manual GHCR login and immutable image selection

Create a short-expiry token with **read:packages only**, from an identity allowed
to read the private Pingo package. No write/delete package scope is needed. Type
it directly into Docker's hidden password prompt over SSM; do not put it in a
command, environment value, URL, user data or Terraform input:

```sh
set +x
sudo docker login ghcr.io --username Joemon24
# This full SHA was published by the verified Phase 4 CI #12.
SOURCE_COMMIT=6d3483f688ad5d3da84ac54c1c7c5b1d398e5f2c
IMAGE_TAG="ghcr.io/joemon24/pingo:$SOURCE_COMMIT"
sudo docker pull "$IMAGE_TAG"
IMAGE_REF=$(sudo docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE_TAG")
case "$IMAGE_REF" in ghcr.io/joemon24/pingo@sha256:*) ;; *) exit 1;; esac
sed -i '/^PINGO_IMAGE=/d' .env
printf 'PINGO_IMAGE=%s\n' "$IMAGE_REF" >> .env
sudo docker logout ghcr.io
unset IMAGE_REF
```

Docker may retain registry credentials in its local login file until logout;
never display or commit that file. Revoke the token after pulling. The IAM
instance role does not authenticate to GHCR. Future deployments must select an
actually published, reviewed full-SHA image; a source tag and a content digest
identify different things. This deployment uses the inspected content digest.

Use only the standalone AWS Compose file, which has **no Prometheus service**:

```sh
pingo() {
  sudo docker compose --project-directory /opt/pingo --env-file /opt/pingo/.env \
    -f /opt/pingo/terraform/compose.aws.yaml "$@"
}
pingo config --services
pingo pull postgres
pingo up -d --no-build --pull never
pingo ps -a
curl --fail --max-time 20 http://127.0.0.1:8000/live
curl --fail --max-time 20 http://127.0.0.1:8000/ready
```

The service list must contain postgres, migrate, seed, app and poller only.
Migration and non-overwriting seed must exit 0 before app/poller start. The
ConfigMap equivalent here is Compose environment: `DRY_RUN=true` and
`DELIVERY_ENABLED=false` are forced. Containers have bounded memory/swap; the
only host port is `127.0.0.1:8000`. Metrics remain on the trusted Docker network,
without host mappings. These EC2 runtime checks are all UNVERIFIED.

The private app image is already cached before logout; the later pull selects
only public PostgreSQL. `--pull never` refuses an unexpected registry fetch. If
the selected app digest is missing, stop and authenticate/pull deliberately;
do not build a replacement image on the micro instance.

## Operator only: private web tunnel

On the laptop, from the repository root in a separate authenticated terminal:

```sh
TF_BIN="$PWD/terraform-tools.tmp/terraform"
INSTANCE_ID=$("$TF_BIN" -chdir=terraform output -raw instance_id)
aws ssm start-session --region ap-south-1 --target "$INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["8000"],"localPortNumber":["18080"]}'
```

Open `http://127.0.0.1:18080`; the dashboard still requires its reviewer login.
No public port 8000, 5432, 9090 or 9100 is opened. Tunnel/authentication success
is UNVERIFIED until tested by the operator.

## Memory, OOM and disk checks

Inside the instance, after bootstrap and again under a small workload:

```sh
free -h
swapon --show
sudo docker stats --no-stream
sudo journalctl -k --since '30 minutes ago' --no-pager | grep -Ei 'out of memory|oom|killed process' || true
sudo journalctl -u docker --since '30 minutes ago' --no-pager
sudo docker inspect --format '{{.Name}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' $(sudo docker ps -aq --filter label=com.docker.compose.project=pingo-aws)
df -h /
```

1 GiB RAM is a constraint, not a proven capacity target. Swap can avoid some
host OOM events but is slow and cannot override a container's memory/swap limit.
Exit 137 alone does not establish OOM; inspect OOMKilled and kernel logs. Standard
CPU-credit mode prevents Unlimited surplus-credit billing but can throttle the
host. Do not build images or run Prometheus/Trivy on this micro instance. Any
increase in instance size must be reviewed for eligibility and cost first.

## Operator only: outbound-443 networking drill

This is a deliberate connectivity outage, **not executed here**. It can break
SSM itself. First confirm a separate, working laptop/console session with IAM
permission to restore this exact SG. Record INSTANCE_ID and SG_ID locally before
the outage; do not rely on commands inside EC2 to repair its network. The
instance role intentionally has no EC2 SG-edit permissions.

Before breaking access, run inside the SSM shell:

```sh
getent hosts ghcr.io
curl --silent --show-error --connect-timeout 5 --max-time 10 \
  --output /dev/null --write-out '%{http_code}\n' https://ghcr.io/v2/
ip route
curl --fail --max-time 20 http://127.0.0.1:8000/ready
```

An anonymous GHCR 401 still proves DNS/TLS/HTTPS connectivity. On the **laptop**,
prepare the exact original rule and check restore authorization before revoking:

```sh
TF_BIN="$PWD/terraform-tools.tmp/terraform"
INSTANCE_ID=$("$TF_BIN" -chdir=terraform output -raw instance_id)
SG_ID=$("$TF_BIN" -chdir=terraform output -raw security_group_id)
HTTPS_RULE='[{"IpProtocol":"tcp","FromPort":443,"ToPort":443,"IpRanges":[{"CidrIp":"0.0.0.0/0","Description":"HTTPS outbound"}]}]'
aws ec2 authorize-security-group-egress --region ap-south-1 --group-id "$SG_ID" \
  --ip-permissions "$HTTPS_RULE" --dry-run
```

Expected authorization check: `DryRunOperation`, not `UnauthorizedOperation`.
Keep the independent console open and restore command ready, then on the laptop:

```sh
aws ec2 revoke-security-group-egress --region ap-south-1 --group-id "$SG_ID" \
  --ip-permissions "$HTTPS_RULE"
```

If the existing SSM shell remains usable, repeat `getent`, a **new** curl process
to GHCR, and the localhost readiness check. DNS can still work while fresh
HTTPS connections fail, and `/ready` can stay 200 because it checks DB/config,
not provider connectivity. SG connection tracking may preserve existing
connections; immediate disconnection is not guaranteed. Do not keep waiting for
a broken SSM session or open inbound SSH as a workaround.

Restore promptly from the **laptop or console**, independent of instance access:

```sh
aws ec2 authorize-security-group-egress --region ap-south-1 --group-id "$SG_ID" \
  --ip-permissions "$HTTPS_RULE"
```

If the rule already exists, inspect rather than adding broader access. Reconnect
SSM, repeat fresh HTTPS/local probes, inspect agent/service status, and personally
run `terraform plan` to reconcile any manual drift. Do not apply a plan that
replaces the instance just to repair an SG rule. Record before/broken/restored
statuses and timestamps; no drill result is claimed here.

## Cost, Free plan and teardown

Indicative Mumbai list-price estimate for 730 running hours, before credits and
tax: t3.micro about $8.18, one public IPv4 $3.65, and 20 GiB gp3 about $1.82:
**about $13.65/month**. Swap is inside the existing disk, not an extra volume.
Transfer, snapshots, optional logging and provider API charges are additional.
No NAT/ALB/RDS/endpoints are included. Confirm current prices and eligible
services/credits in the console before planning/applying.

Current AWS Free plan terms use credits and expiry, not an unconditional promise
that every eligible instance is free forever. Account plan, remaining credits,
expiry, regional instance/AMI eligibility and permissions are UNVERIFIED here.
Billing alerts are not a hard spending cap. Stopping EC2 stops compute charges,
but EBS persists and remains billable; automatic public IPv4 can change after a
stop/start, while SSM continues to use the instance ID once it reconnects.

For teardown, first stop the app cleanly and make/verify any required private,
encrypted database backup outside git. Backups and restore are not implemented
or tested by this phase. `pingo down` preserves the Docker database volume;
`pingo down -v` deletes it. Instance replacement or termination deletes the root
EBS disk and that database volume regardless of Compose's volume-preservation
behavior.

On the laptop, review and execute teardown personally:

```sh
"$TF_BIN" -chdir=terraform plan -destroy
"$TF_BIN" -chdir=terraform destroy
```

Then inspect the Mumbai console for the tagged instance, EBS volume, public IP,
SG, subnets, IGW and VPC; inspect IAM for the role/profile. Retained snapshots or
other independently created resources are not removed automatically. Preserve
local state until teardown is confirmed; deleting state is not teardown. Do not
use broad account-wide delete commands to clear an ownership conflict.

References: [AL2023 public AMI parameters](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/finding-an-ami-parameter-store.html),
[SSM sessions and port forwarding](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html),
[EC2 Free Tier](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html),
[AWS IPv4 pricing](https://aws.amazon.com/vpc/pricing/),
[Mumbai compute estimate](https://www.doit.com/compute/compute/aws/ap-south-1/t3.micro),
[regional gp3 estimate](https://zoorik.com/ebs-and-azure-disk-pricing).

## Verification record

Executed locally on 2026-12-05, using Terraform 1.17.3 on darwin_arm64:

| Check | Real result |
| --- | --- |
| Branch prerequisite | Kubernetes PR #5 merged; branch created from refreshed origin/main `c71aec1` |
| CLI package | Official Terraform 1.17.3 darwin_arm64 archive checksum passed |
| `init -backend=false -input=false` | Exit 0; AWS provider 6.75.0 installed, signed by HashiCorp |
| `providers lock -platform=darwin_arm64 -platform=linux_amd64` | Exit 0; signed packages verified and checksums recorded for both platforms |
| `fmt -check -recursive` | Exit 0; no formatting changes required |
| `validate -json` | Exit 0; `valid=true`, 0 errors, 0 warnings, empty diagnostics |
| `bash -n user-data.sh.tftpl` | Exit 0; syntax only, bootstrap not executed |
| Standalone Compose config | Quiet parse passed with `/dev/null` env input and dummy interpolation values; exactly postgres, migrate, seed, app and poller |
| Ignore rules | Provider cache, tfvars/JSON, state and saved-plan paths confirmed ignored; no state file created |
| Diff whitespace | `git diff --check` passed |

Linux AMD64 package checksums were locked, but Linux execution is UNVERIFIED.
The existing application pytest suite was not rerun: no application Python code
was changed, and the executed checks target the new IaC/configuration.

AWS plan, apply, AMI/AZ resolution, Free plan eligibility, IAM permissions,
bootstrap, application startup, SSM tunnel, memory/OOM behavior, registry
login/pull, networking drill and destroy are **UNVERIFIED**. No AWS commands,
plan/apply/destroy, or credential-file reads were performed. Step 3 begins only
after the operator applies and reports a redacted result.

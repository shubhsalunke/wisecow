<div align="center">

# Wisecow — DevOps Practical Assessment

**Containerized, Kubernetes-deployed, TLS-secured web application with automated GitHub Actions CI/CD and Linux operations scripts.**

![Docker](https://img.shields.io/badge/Docker-Ubuntu_24.04-2496ED?style=flat-square&logo=docker&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-Kustomize-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
![TLS](https://img.shields.io/badge/TLS-cert--manager-00B388?style=flat-square&logo=letsencrypt&logoColor=white)
![CI/CD](https://img.shields.io/badge/CI%2FCD-GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)
![Bash](https://img.shields.io/badge/Monitoring-Bash-4EAA25?style=flat-square&logo=gnubash&logoColor=white)
![Python](https://img.shields.io/badge/Health_Checker-Python_3-3776AB?style=flat-square&logo=python&logoColor=white)

<br/>

```text
 ___________________________________
< Wisdom is better than guesswork. >
 -----------------------------------
        \   ^__^
         \  (oo)\_______
            (__)\       )\/\
                ||----w |
                ||     ||
```

</div>

---

## Table of Contents

- [Assessment Deliverables Matrix](#assessment-deliverables-matrix)
- [Architecture](#architecture)
- [Key Engineering & Security Highlights](#key-engineering--security-highlights)
- [Repository Structure](#repository-structure)
- [Problem Statement 1: Containerization, Kubernetes, TLS & CI/CD](#problem-statement-1-containerization-kubernetes-tls--cicd)
  - [Quick Start](#1-quick-start)
  - [Dockerization](#2-dockerization)
  - [Kubernetes Deployment & TLS](#3-kubernetes-deployment--tls)
  - [GitHub Actions CI/CD Pipeline](#4-github-actions-cicd-pipeline)
- [Problem Statement 2: Operations Scripts](#problem-statement-2-operations-scripts)
  - [System Health Monitoring Script (Bash)](#1-system-health-monitoring-script-bash)
  - [Application Health Checker (Python 3)](#2-application-health-checker-python-3)
- [Troubleshooting](#troubleshooting)
- [Submission Notes](#submission-notes)

---

## Assessment Deliverables Matrix

Every requirement from the AccuKnox DevOps Trainee Practical Assessment mapped directly to its artifact:

| Problem Statement | Requirement | Artifact | Status |
| :--- | :--- | :--- | :---: |
| **PS-1: Dockerization** | Dockerfile for Wisecow application | [`Dockerfile`](Dockerfile), [`.dockerignore`](.dockerignore) | ✅ |
| **PS-1: Kubernetes** | Deployment & Service manifests | [`k8s/namespace.yaml`](k8s/namespace.yaml), [`k8s/deployment.yaml`](k8s/deployment.yaml), [`k8s/service.yaml`](k8s/service.yaml), [`k8s/kustomization.yaml`](k8s/kustomization.yaml) | ✅ |
| **PS-1: TLS** *(Challenge Goal)* | Secure TLS communication | [`k8s/ingress.yaml`](k8s/ingress.yaml), [`k8s/tls-cert-manager.yaml`](k8s/tls-cert-manager.yaml) | ✅ |
| **PS-1: CI/CD** | Automated build & push on commit | [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) (`validate`, `build-and-push`) | ✅ |
| **PS-1: CD** *(Challenge Goal)* | Automated deploy to Kubernetes | [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) (`deploy` job via `KUBECONFIG_B64`) | ✅ |
| **PS-2: Objective 1** | System Health Monitoring Script | [`scripts/system_health_monitor.sh`](scripts/system_health_monitor.sh) *(Bash)* | ✅ |
| **PS-2: Objective 4** | Application Health Checker | [`scripts/app_health_checker.py`](scripts/app_health_checker.py) *(Python 3)* | ✅ |

---

## Architecture

### 1. CI/CD Pipeline Flow (`.github/workflows/ci-cd.yml`)

```text
  ┌─────────────────────┐
  │  Push / PR to main  │  (or manual workflow_dispatch)
  └──────────┬──────────┘
             │
             ▼
  ┌──────────────────────────────────────────────────────────────────┐
  │  Job 1: validate  (permissions: contents: read)                  │
  │   • Hadolint (Dockerfile)          • py_compile (Python)         │
  │   • bash -n + shellcheck (Bash)    • PyYAML (k8s/*.yaml)         │
  └──────────┬───────────────────────────────────────────────────────┘
             │
             ▼
  ┌──────────────────────────────────────────────────────────────────┐
  │  Job 2: build-and-push  (permissions: contents: read, packages)  │
  │   • Docker Buildx + GHA layer cache                              │
  │   • PR: build only (push: false)                                 │
  │   • Push / manual: push to ghcr.io/<owner>/<repo>                │
  │     Tags: sha-<7chars>  |  branch  |  latest                     │
  └──────────┬───────────────────────────────────────────────────────┘
             │
             ├─── KUBECONFIG_B64 NOT set ──► Skip cleanly (::notice::)
             │
             ▼    KUBECONFIG_B64 IS set (push to main / manual)
  ┌──────────────────────────────────────────────────────────────────┐
  │  Job 3: deploy  (environment: production)                        │
  │   • Decode kubeconfig to temp file (chmod 600, deleted always)   │
  │   • Inject exact sha-<7chars> image into k8s/deployment.yaml     │
  │   • kubectl apply -k k8s/  &&  kubectl rollout status (120s)     │
  └──────────────────────────────────────────────────────────────────┘
```

### 2. Kubernetes Runtime, TLS & Operations Flow

```text
                              ┌───────────────────────────┐
                              │     Client / Browser      │
                              └─────────────┬─────────────┘
                                            │
                       HTTP :80 (308 ──►)   │   HTTPS :443 (TLS)
                                            ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │  Kubernetes Cluster  (namespace: wisecow)                            │
  │                                                                      │
  │  ┌────────────────────────────────────┐   ┌───────────────────────┐  │
  │  │  NGINX Ingress: wisecow            │◄──┤  Secret: wisecow-tls  │  │
  │  │  Host: wisecow.local               │   └───────────▲───────────┘  │
  │  │  force-ssl-redirect: "true"        │               │              │
  │  └─────────────────┬──────────────────┘   ┌───────────┴───────────┐  │
  │                    │ HTTP :80             │     cert-manager      │  │
  │                    ▼                      │ ClusterIssuer + Cert  │  │
  │  ┌────────────────────────────────────┐   │ (auto-issue & renew)  │  │
  │  │  Service: wisecow  (ClusterIP)     │   └───────────────────────┘  │
  │  │  port: 80  ──►  targetPort: 4499   │                              │
  │  └────────┬──────────────────┬────────┘                              │
  │           │                  │                                       │
  │           ▼                  ▼                                       │
  │  ┌─────────────────┐  ┌─────────────────┐   ┌─────────────────────┐  │
  │  │ Pod 1: wisecow  │  │ Pod 2: wisecow  │   │  PS-2 Ops Scripts   │  │
  │  │ Port: 4499      │  │ Port: 4499      │◄──┤ • app_health_checker│  │
  │  │ UID/GID: 10001  │  │ UID/GID: 10001  │   │   (HTTP/HTTPS probe)│  │
  │  │ tcpSocket probe │  │ tcpSocket probe │   │ • system_health_mon │  │
  │  │ 25m-100m CPU    │  │ 25m-100m CPU    │   │   (CPU/Mem/Disk/PS) │  │
  │  │ 32Mi-64Mi RAM   │  │ 32Mi-64Mi RAM   │   └─────────────────────┘  │
  │  └─────────────────┘  └─────────────────┘                            │
  └──────────────────────────────────────────────────────────────────────┘
```

### Component Breakdown

| Layer | Component | Protocol / Port | Role |
| :--- | :--- | :--- | :--- |
| **Edge / TLS** | `NGINX Ingress` | `HTTP :80` → `HTTPS :443` | Terminates TLS using `wisecow-tls` and forces HTTPS redirects |
| **Certificates** | `cert-manager` | Cluster API | Issues & auto-renews `wisecow-tls` (90-day duration, 15-day renew window) |
| **Discovery** | `Service: wisecow` | `TCP :80 → :4499` | Stable internal `ClusterIP` endpoint load-balancing across pods |
| **Compute** | `Deployment: wisecow` | `TCP :4499` | Runs `2` hardened non-root replicas with rolling zero-downtime updates |
| **Observability** | `scripts/*` | HTTP / `/proc` | External endpoint uptime checks (Python) & host resource alerts (Bash) |

---

## Key Engineering & Security Highlights

| Area | Design Choice | Benefit |
| :--- | :--- | :--- |
| **Container Runtime** | Non-root user `wisecow` (`UID/GID 10001`), owned `/app` | Least privilege while keeping `wisecow.sh`'s `mkfifo response` writable |
| **Runtime Dependencies** | `fortune-mod`, `cowsay`, `netcat-openbsd`, `PATH=/usr/games:...` | Prevents classic `nc -lN` and `/usr/games` lookup failures |
| **Pod Hardening** | `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `drop: [ALL]`, `seccompProfile: RuntimeDefault` | Hardened container security posture |
| **High Availability** | `2` replicas, `RollingUpdate` (`maxUnavailable: 0`), CPU/memory requests & limits | Zero-downtime deployments and predictable scheduling |
| **Health Probes** | `tcpSocket` readiness & liveness probes on port `4499` | Avoids false rejections from `wisecow.sh`'s minimal `HTTP/1.1 200` status line |
| **TLS Automation** | NGINX Ingress forced SSL redirect + `cert-manager` | Automated certificate lifecycle; manual `openssl` & Let's Encrypt options included |
| **CI/CD Security** | Job-scoped `permissions`, concurrency guard, lowercase GHCR ref, temp kubeconfig cleanup | Prevents racing deploys, privilege over-granting, and credential leaks |
| **Portable Ops Scripts** | Pure Bash + Python 3 standard library only | Zero third-party package installation required |

---

## Repository Structure

```text
.
├── .dockerignore
├── .github/
│   └── workflows/
│       └── ci-cd.yml              # Lint, validate, Docker build/push (GHCR), & K8s CD
├── Dockerfile                     # Non-root Ubuntu 24.04 image for Wisecow
├── k8s/
│   ├── namespace.yaml             # wisecow namespace
│   ├── deployment.yaml            # 2-replica Deployment (securityContext, resources, probes)
│   ├── service.yaml               # ClusterIP Service (port 80 -> 4499)
│   ├── ingress.yaml               # NGINX Ingress (TLS + forced HTTPS redirect)
│   ├── tls-cert-manager.yaml      # cert-manager self-signed ClusterIssuer & Certificate
│   └── kustomization.yaml         # Applies all manifests together via `kubectl apply -k k8s/`
├── scripts/
│   ├── system_health_monitor.sh   # PS-2 Objective 1: Linux System Health Monitor (Bash)
│   └── app_health_checker.py      # PS-2 Objective 4: HTTP/HTTPS Health Checker (Python 3)
├── wisecow.sh                     # Original Wisecow web server script (port 4499)
├── LICENSE
└── README.md
```

---

## Problem Statement 1: Containerization, Kubernetes, TLS & CI/CD

### 1. Quick Start

```bash
# Run locally without Docker
sudo apt install fortune-mod cowsay netcat-openbsd -y
export PATH="/usr/games:${PATH}"
./wisecow.sh
# -> http://localhost:4499

# Or run with Docker
docker build -t wisecow:local .
docker run --rm -p 4499:4499 wisecow:local
# -> http://localhost:4499
```

### 2. Dockerization

The [`Dockerfile`](Dockerfile) builds on `ubuntu:24.04`, installs `fortune-mod`, `cowsay`, and `netcat-openbsd`, adds `/usr/games` to `PATH`, creates non-root user `wisecow` (`10001:10001`), ensures `/app` is owned by `wisecow` for the FIFO pipe (`response`), and exposes port `4499`.

```bash
docker build -t wisecow:local .
docker run --rm -d --name wisecow -p 4499:4499 wisecow:local
curl -i http://localhost:4499
docker stop wisecow
```

### 3. Kubernetes Deployment & TLS

> [!IMPORTANT]
> Before applying [`k8s/deployment.yaml`](k8s/deployment.yaml) manually, make sure the `ghcr.io/shubhsalunke/wisecow:latest` package has been pushed by GitHub Actions (and is accessible to your cluster). When deploying through GitHub Actions, the pipeline substitutes the exact `sha-<7chars>` tag automatically.

#### Default: Automated TLS with `cert-manager` + NGINX Ingress

```bash
# 1. Install cert-manager (skip if already present)
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/latest/download/cert-manager.yaml
kubectl rollout status deployment/cert-manager -n cert-manager --timeout=120s

# 2. Deploy the complete Wisecow stack
kubectl apply -k k8s/
kubectl rollout status deployment/wisecow -n wisecow --timeout=120s

# 3. Verify pods, service, ingress, and TLS certificate
kubectl get pods,svc,ingress,certificate -n wisecow
```

Add `<INGRESS_IP> wisecow.local` to `/etc/hosts` and verify HTTPS:

```bash
curl -I http://wisecow.local     # Expect HTTP -> HTTPS redirect (308)
curl -k https://wisecow.local    # Expect 200 with cowsay wisdom (-k for self-signed cert)
```

> [!TIP]
> To test the Service directly without Ingress, run `kubectl port-forward svc/wisecow 4499:80 -n wisecow` and visit `http://127.0.0.1:4499`.

<details>
<summary><b>Alternative Option B: Manual Self-Signed TLS Secret (Without <code>cert-manager</code>)</b></summary>

```bash
kubectl apply -f k8s/namespace.yaml -f k8s/deployment.yaml -f k8s/service.yaml

openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout /tmp/wisecow.key \
  -out /tmp/wisecow.crt \
  -subj "/CN=wisecow.local/O=Wisecow" \
  -addext "subjectAltName=DNS:wisecow.local"

kubectl create secret tls wisecow-tls \
  --cert=/tmp/wisecow.crt \
  --key=/tmp/wisecow.key \
  -n wisecow
rm -f /tmp/wisecow.key /tmp/wisecow.crt

# Remove the cert-manager.io/cluster-issuer annotation if cert-manager is not installed
kubectl apply -f k8s/ingress.yaml
```

</details>

<details>
<summary><b>Alternative Option C: Production TLS with Let's Encrypt</b></summary>

For a cluster with a public DNS record pointing to your Ingress IP, create an ACME `ClusterIssuer`:

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    email: you@example.com
    server: https://acme-v02.api.letsencrypt.org/directory
    privateKeySecretRef:
      name: letsencrypt-prod-key
    solvers:
      - http01:
          ingress:
            class: nginx
```

Then replace `wisecow.local` with your domain and `selfsigned-cluster-issuer` with `letsencrypt-prod` in `k8s/ingress.yaml` and `k8s/tls-cert-manager.yaml`.

</details>

### 4. GitHub Actions CI/CD Pipeline

Workflow: [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml)

| Job | Runs On | Actions Performed |
| :--- | :--- | :--- |
| **`validate`** | Push, PR, manual | Lints `Dockerfile` (Hadolint), validates shell scripts (`bash -n`, `shellcheck`), compiles/checks `app_health_checker.py`, parses all `k8s/*.yaml` files |
| **`build-and-push`** | Push, PR *(build-only)*, manual | Computes lowercase `ghcr.io/<owner>/<repo>` tag, builds with Docker Buildx + GHA layer cache, pushes `sha-<7chars>`, branch, and `latest` on non-PR events |
| **`deploy`** | Push to `main`, manual | When `KUBECONFIG_B64` is configured, injects the new `sha-<7chars>` image tag, runs `kubectl apply -k k8s/`, waits for rollout, and cleans up the temp kubeconfig (`if: always()`); otherwise skips cleanly with a `::notice::` |

#### Secrets & Permissions

| Name | Required | Purpose |
| :--- | :---: | :--- |
| `GITHUB_TOKEN` | Built-in | Pushes images to `ghcr.io` (`packages: write` scoped strictly to `build-and-push`). Enable **Read and write permissions** in **Settings → Actions → General → Workflow permissions** |
| `KUBECONFIG_B64` | Optional *(CD)* | Base64-encoded kubeconfig for automated cluster deployment: `base64 -w0 ~/.kube/config` |

---

## Problem Statement 2: Operations Scripts

### 1. System Health Monitoring Script (Bash)

File: [`scripts/system_health_monitor.sh`](scripts/system_health_monitor.sh)

Monitors **CPU usage** (1-second `/proc/stat` delta), **memory usage** (`/proc/meminfo` via `MemAvailable`), **disk space** (`df -P`), and **running process count** (`ps`). Writes timestamped `OK` / `ALERT` entries to console and log file, prints the top 5 CPU/memory processes on alert, and supports CLI flags + environment variables.

| Flag | Env Var | Default | Description |
| :--- | :--- | :--- | :--- |
| `--cpu-threshold N` | `CPU_THRESHOLD` | `80` | Alert when CPU usage `> N%` |
| `--mem-threshold N` | `MEM_THRESHOLD` | `80` | Alert when memory usage `> N%` |
| `--disk-threshold N` | `DISK_THRESHOLD` | `80` | Alert when disk usage `> N%` |
| `--proc-threshold N` | `PROC_THRESHOLD` | `500` | Alert when running process count `> N` |
| `--disk-path PATH` | `DISK_PATH` | `/` | Target filesystem path for `df` |
| `--log-file PATH` | `LOG_FILE` | `system_health.log` | Log file path (`-` for console only) |

**Exit codes:** `0` = all healthy · `1` = threshold(s) exceeded · `2` = invalid arguments

```bash
# Run with default thresholds (80% CPU/Mem/Disk, 500 processes)
./scripts/system_health_monitor.sh

# Run with custom thresholds & log file
./scripts/system_health_monitor.sh \
  --cpu-threshold 75 \
  --mem-threshold 80 \
  --disk-threshold 85 \
  --proc-threshold 400 \
  --log-file /var/log/system_health.log

# Optional cron schedule (every 5 minutes)
# */5 * * * * /path/to/wisecow/scripts/system_health_monitor.sh --log-file /var/log/system_health.log
```

**Sample Output — Healthy (`exit 0`):**

```text
[2026-12-25T11:36:19Z] [INFO] System health check started on host=ip-172-31-30-247
[2026-12-25T11:36:19Z] [OK] CPU usage: 1.5% (threshold: <= 80%)
[2026-12-25T11:36:19Z] [OK] Memory usage: 13.8% (threshold: <= 80%)
[2026-12-25T11:36:19Z] [OK] Disk usage on '/': 34% (threshold: <= 80%)
[2026-12-25T11:36:19Z] [OK] Running processes: 177 (threshold: <= 500)
[2026-12-25T11:36:19Z] [OK] Health check completed: all metrics are healthy
```

<details>
<summary><b>View Sample Output — Alert Mode (<code>exit 1</code>)</b></summary>

```text
[2026-12-25T11:36:20Z] [INFO] System health check started on host=ip-172-31-30-247
[2026-12-25T11:36:20Z] [OK] CPU usage: 5.0% (threshold: <= 80%)
[2026-12-25T11:36:20Z] [OK] Memory usage: 13.8% (threshold: <= 80%)
[2026-12-25T11:36:20Z] [ALERT] Disk usage on '/' is 34% (threshold: > 1%)
[2026-12-25T11:36:20Z] [ALERT] Running processes: 177 (threshold: > 1)
[2026-12-25T11:36:20Z] [INFO] Top 5 processes by CPU/MEM:
[2026-12-25T11:36:20Z] [INFO]       PID COMMAND         %CPU %MEM
[2026-12-25T11:36:20Z] [INFO]     60451 node             4.0  3.5
[2026-12-25T11:36:20Z] [INFO]     60491 agy              1.1  4.6
[2026-12-25T11:36:20Z] [INFO]     60260 node             0.9  1.7
[2026-12-25T11:36:20Z] [INFO]     60417 sshd-session     0.1  0.1
[2026-12-25T11:36:20Z] [INFO]     60833 node             0.1  0.8
[2026-12-25T11:36:20Z] [ALERT] Health check completed with 2 alert(s)
```

</details>

---

### 2. Application Health Checker (Python 3)

File: [`scripts/app_health_checker.py`](scripts/app_health_checker.py)

Evaluates one or more HTTP/HTTPS endpoints using status codes, detects timeouts/DNS/connection/TLS errors, supports retries, self-signed TLS verification bypass (`-k`), continuous uptime tracking, JSON output, and log files — using only the Python 3 standard library.

| Flag | Default | Description |
| :--- | :--- | :--- |
| `urls` / `--url` | — | One or more `http://` or `https://` target URLs |
| `--expected-status` | `200-399` | Allowed HTTP status codes or ranges (e.g., `200,204,302`) |
| `--timeout` | `5.0` | Per-request timeout in seconds |
| `--retries` | `1` | Retry attempts after a failed check |
| `--retry-delay` | `1.0` | Delay between retries in seconds |
| `--interval` | `0` | Seconds between rounds (`0` = single check) |
| `--count` | `0` | Total rounds when `--interval > 0` (`0` = run until Ctrl+C) |
| `--no-follow-redirects` | `false` | Inspect `3xx` responses directly instead of following redirects |
| `-k`, `--insecure` | `false` | Skip TLS cert verification (useful for self-signed Ingress certs) |
| `--json` | `false` | Output structured JSON report with uptime summary |
| `--log-file PATH` | `None` | Append timestamped results to a log file |

**Exit codes:** `0` = all checks `UP` · `1` = one or more checks `DOWN` · `2` = invalid arguments

```bash
# Single health check against local Wisecow
python3 scripts/app_health_checker.py http://127.0.0.1:4499

# Check TLS Ingress endpoint (self-signed cert) with JSON output
python3 scripts/app_health_checker.py -k --json https://wisecow.local

# Continuous uptime monitoring (3 rounds, 2s apart) with logging
python3 scripts/app_health_checker.py --interval 2 --count 3 --retries 1 \
  --log-file /tmp/app_health.log \
  http://127.0.0.1:4499
```

**Sample Output:**

```text
[2026-12-25T11:36:23Z] [UP  ] http://127.0.0.1:4499 code=200 latency=10.3ms attempts=1 reason=OK
```

---

## Troubleshooting

<details>
<summary><b>Click to expand common issues & fixes</b></summary>

| Symptom | Root Cause | Solution |
| :--- | :--- | :--- |
| `mkfifo: cannot create fifo 'response': Permission denied` | Non-root user lacks write permission in `/app` | Keep `chown wisecow:wisecow /app` in [`Dockerfile`](Dockerfile) |
| `Install prerequisites.` on container startup | `cowsay`/`fortune` missing from `PATH` (`/usr/games`) | Keep `ENV PATH="/usr/games:${PATH}"` in [`Dockerfile`](Dockerfile) |
| `nc: invalid option -- 'N'` | `netcat-traditional` installed instead of OpenBSD netcat | Install `netcat-openbsd` (configured in [`Dockerfile`](Dockerfile)) |
| `ImagePullBackOff` on manual deploy | Image not yet pushed or GHCR package is private | Run the CI/CD workflow first and ensure the package is public or configured with an `imagePullSecret` |
| `no matches for kind "ClusterIssuer"` | `cert-manager` CRDs missing in the cluster | Install `cert-manager` first (Default option) or use Option B (`openssl`) |
| `ghcr.io` push fails with `403 permission_denied` | Workflow lacks package write access | Enable **Read and write permissions** under repo **Settings → Actions → General** |

</details>

---

## Submission Notes

> [!NOTE]
> **Repository visibility:** The assessment prompt lists both *"A private GitHub repository"* under *Expected Artifacts* (and the original upstream README asks to grant access to `nyrahul`) and *"The GitHub repository should be set to public"* under *Access Control*. Double-check which visibility your submission form expects before sharing the repository URL.

- **Verification performed locally:** Shell syntax checks (`bash -n`), Python bytecode compile (`py_compile`), YAML validation & cross-reference verification across all `k8s/` manifests and `ci-cd.yml`, live tests of `system_health_monitor.sh` (healthy, alert, and invalid-arg paths), and live HTTP tests of `app_health_checker.py` (including `200`, `302`, `404`, `500`, timeout, closed port, JSON output, continuous uptime, and mocked `wisecow.sh` after a simulated kubelet `tcpSocket` probe).
- **Verified in CI / target cluster:** Docker image build, `hadolint`, `shellcheck`, and Kubernetes rollout run via GitHub Actions once pushed to your GitHub repository.

# MLOps Lab Platform

A reproducible local Kubernetes platform for hands-on MLOps practice. Everything runs on a Kind cluster with production-style patterns: secrets in Vault (delivered via External Secrets Operator), SSO via Keycloak (OIDC), TLS on every service (cert-manager + mkcert), and real domain names (`*.lab.test`) instead of port-forwarding.

This repo is the **infrastructure layer**. Application/exercise code (DAGs, training scripts) lives in separate repos that consume this platform.

---

## What's deployed — the two layers

The platform splits into a **supporting infrastructure layer** (the generic
Kubernetes/platform plumbing any app would need) and an **MLOps tooling layer**
(the components that actually do machine-learning work). The MLOps tools sit *on
top of* and consume the infra layer (secrets, TLS, SSO, object storage, DB).

### Supporting infrastructure layer (the platform plumbing)

| Tool | What it is | How it's used here |
|---|---|---|
| **Kind** | Kubernetes-in-Docker | The 3-node local cluster everything runs on |
| **nginx-ingress** | Ingress controller | Single entrypoint on host 80/443; routes `*.lab.test` to services; exposes Prometheus metrics (the always-on signal for KEDA) |
| **cert-manager + mkcert** | TLS cert lifecycle + local CA | Issues a browser-trusted cert for every `*.lab.test` host so all traffic is HTTPS |
| **CoreDNS rewrite** | Split-horizon DNS | Pods and browsers resolve the same `*.lab.test` names (pods → ingress ClusterIP) |
| **HashiCorp Vault** | Secrets backend | Single source of truth for every password/key/client-secret; Postgres-backed, K8s-auth |
| **External Secrets Operator** | Vault → K8s Secret bridge | Each service's `ExternalSecret` pulls its secrets from Vault into native K8s Secrets — no secrets in git |
| **Keycloak** | OIDC identity provider | One login for every UI (Airflow, MLflow, Grafana, JupyterHub); groups → app roles |
| **PostgreSQL** | Shared metadata DB | Backing store for MLflow, Airflow, Keycloak, Vault, JupyterHub |
| **MinIO** | S3-compatible object store | Artifact/model/log store for MLflow, Airflow, Feast offline, DVC |
| **KEDA** | Event-driven autoscaler | Scale-to-zero / request-based scaling for served models (monitoring exercise) |

### MLOps tooling layer (the ML workflow)

| Tool | Role in the ML lifecycle | How it's used here |
|---|---|---|
| **JupyterHub** | Experimentation | Multi-user notebooks (SSO, per-user PVC) — where a DS explores data & prototypes |
| **Feast** | Feature store | Serves consistent features offline (training) + online (Redis, low-latency serving) |
| **Airflow** | Orchestration | Schedules/runs the pipelines (ETL, `feast_apply`, materialize, train) via KubernetesExecutor |
| **MLflow** | Experiment tracking + registry | Logs params/metrics/artifacts; versions and stages models |
| **DVC** | Data/version control | Tracks datasets/artifacts in MinIO alongside git (used from the Airflow/Jupyter images) |
| **KServe** | Model serving | Deploys registered models as `InferenceService`s (e.g. the Feast fraud-detector) |
| **kube-prometheus-stack + Loki** | Observability | Metrics (Prometheus/Grafana) + logs (Loki/Promtail) for the platform and served models |

> **Typical flow:** explore in **JupyterHub** → define features in **Feast** →
> orchestrate ETL/training with **Airflow** → track runs & register the model in
> **MLflow** (artifacts in **MinIO**, versioned with **DVC**) → serve with
> **KServe** → watch it in **Grafana/Loki**, autoscale with **KEDA**. Throughout,
> **Vault/ESO** supply secrets, **Keycloak** gates access, and **cert-manager**
> secures every hop.

### Companion repo — `kubeflow-mlops-lab`

A **separate** repo/cluster covers the same MLOps lifecycle with the
**Kubeflow** stack instead of the best-of-breed assembly here — Kubeflow
Pipelines (orchestration), Katib (HPO), Trainer v2 (distributed training),
Notebooks, Model Registry, KServe, plus Dex→Keycloak identity federation. It's a
deliberate contrast: this repo wires *individual* CNCF/MLOps tools together;
the Kubeflow lab uses an *integrated* ML platform.

---

> ### ⚠️ This is a local learning lab — not a production deployment
>
> This platform deliberately uses **production-style patterns** (Vault + ESO for
> secrets, Keycloak SSO, cert-manager TLS, real hostnames, least-privilege Vault
> roles, wrapper charts that map 1:1 to future ArgoCD Apps) — that's the point: to
> practice the *shapes* of a real platform. But it still runs on a single
> developer machine and takes lab-grade shortcuts. **Don't copy it into a real
> cluster as-is.** A non-exhaustive list of what changes in production:
>
> | Lab choice (here) | Production direction |
> |---|---|
> | Kind, single host, ports 80/443 mapped to the control-plane node | Managed K8s (EKS/GKE/AKS), multi-node, cloud LoadBalancer / external ingress |
> | mkcert local CA | Real CA (Let's Encrypt / corporate PKI) with automated rotation |
> | Vault dev-grade: 1 unseal share, manual unseal, Postgres storage | HA Vault (Raft / integrated storage), auto-unseal (KMS/HSM), ≥3 nodes, audit log → `[[project-future-vault-ha]]` |
> | Vault's own Postgres password in a gitignored local file | Bootstrapped via cloud secret manager / KMS, never on disk in plaintext |
> | Single shared PostgreSQL for every service | Managed DBs (RDS/Cloud SQL), per-service instances, backups, HA |
> | MinIO in-cluster object store | Managed object storage (S3/GCS/Azure Blob) with lifecycle + IAM |
> | Single-replica components, no quotas/NetworkPolicies/PDBs | HA replicas, ResourceQuotas, NetworkPolicies, PodDisruptionBudgets |
> | Lab passwords documented in this README + realm import | All secrets generated, rotated, and sourced only from Vault/secret manager |
> | `kind load` images (no registry) | Private registry + image signing + vulnerability scanning |
> | Manual `helm install` + `kubectl apply` ordered by hand | GitOps (ArgoCD/Flux) app-of-apps → `[[project-future-gitops-argocd]]` |
>
> The **Credentials (lab only)** table below exists *because* this is a lab —
> those values must never appear in a production repo.

---

## Stack

| Component | Purpose | Namespace | Deploy form |
|-----------|---------|-----------|-------------|
| Kind cluster (`mlops`) | 3-node local K8s | — | `kind` |
| nginx-ingress | Ingress controller (host ports 80/443) + Prometheus metrics | `ingress-nginx` | helm + bootstrap values |
| cert-manager | Issues TLS certs from the mkcert CA | `cert-manager` | helm + bootstrap values |
| External Secrets Operator | Vault → K8s Secret bridge | `external-secrets` | helm + bootstrap values |
| local-path-provisioner | Host-disk-backed PVs | `local-path-storage` | manifest |
| PostgreSQL | Shared metadata DB (mlflow, airflow, keycloak, vault) | `mlops` | helm + `components/` values |
| MinIO | S3-compatible artifact/log store | `mlops` | helm + `components/` values |
| HashiCorp Vault | Secrets backend (Postgres-backed) | `vault` | helm + `components/` values |
| Keycloak | OIDC identity provider | `keycloak` | wrapper chart |
| MLflow + oauth2-proxy | Tracking server behind SSO | `mlops` | wrapper chart |
| Airflow | Orchestration (KubernetesExecutor) | `mlops` | wrapper chart |
| kube-prometheus-stack | Metrics + Grafana dashboards (Grafana behind SSO) | `monitoring` | wrapper chart |
| Loki + Promtail | Log aggregation + shipping (→ Grafana) | `monitoring` | helm + `components/` values |
| KEDA | Event-driven autoscaling (incl. scale-to-zero) | `keda` | helm |
| JupyterHub | Multi-user JupyterLab on K8s (Keycloak SSO) | `jupyterhub` | wrapper chart |
| Redis | Feast online feature store backend | `feast` | wrapper chart (bitnami subchart) |
| Feast | Feature store (HTTP API + SDK), git-sync'd catalog | `feast` | wrapper chart |

---

## Architecture

### Secrets flow
```
Vault (Postgres-backed, K8s-auth)
   │  ServiceAccount JWT → Vault role → short-lived token
   ▼
External Secrets Operator (ClusterSecretStore per service)
   ▼
ExternalSecret CRDs (in each wrapper chart)
   ▼
K8s Secrets (generated) → consumed by pods
```
Only secret NOT in Vault: Vault's own Postgres password (chicken-and-egg) — kept in gitignored `C:\mlops-lab\vault-secrets.values.yaml`.

### DNS + TLS
```
Browser → https://<svc>.lab.test (Windows hosts file → 127.0.0.1)
   → Kind host port 443 → nginx-ingress → service
Pods → <svc>.lab.test (CoreDNS rewrite → nginx-ingress ClusterIP)
```
cert-manager issues every cert from the mkcert CA, which is trusted by the browser (`mkcert -install`) and by cert-manager (CA secret). Split-horizon DNS (CoreDNS rewrite) means pods and browsers use the same hostnames.

### Auth
- **Airflow** — native FAB OIDC (`webserver_config.py`), Keycloak groups → Airflow roles
- **MLflow** — oauth2-proxy in front (no native auth), Keycloak OIDC
- **Grafana** — native OIDC (`generic_oauth`), Keycloak groups → Grafana Admin/Editor/Viewer
- **JupyterHub** — native OIDC (`GenericOAuthenticator`), Keycloak groups → Hub admin/regular users
- **MinIO/Vault** — own local auth (root user / token)

---

## Prerequisites

```powershell
winget install --id Kubernetes.kubectl -e
winget install --id Kubernetes.kind -e
winget install --id Helm.Helm -e
winget install --id Python.Python.3.12 -e
winget install --id FiloSottile.mkcert -e
```
Docker Desktop running (Resources: ≥4 CPU, ≥8 GB RAM).

---

## Deploy — full ordered guide

> All `helm`/`kubectl` commands run from the repo root unless noted.

### 1. Kind cluster + storage

```powershell
New-Item -ItemType Directory -Force -Path "C:\mlops-lab\storage\worker1","C:\mlops-lab\storage\worker2"
kind create cluster --config kind/cluster.yaml --image kindest/node:v1.32.0

kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.31/deploy/local-path-storage.yaml
kubectl apply -f kind/local-path-config.yaml
kubectl rollout restart deployment/local-path-provisioner -n local-path-storage
kubectl annotate storageclass local-path storageclass.kubernetes.io/is-default-class=true
kubectl annotate storageclass standard storageclass.kubernetes.io/is-default-class-
```

### 2. Host TLS + DNS setup (one-time)

```powershell
# mkcert: install local CA into Windows trust store
mkcert -install

# Add the lab domains to the Windows hosts file (PowerShell as Administrator)
$h = @"

# MLOps lab
127.0.0.1 keycloak.lab.test airflow.lab.test mlflow.lab.test minio.lab.test minio-api.lab.test vault.lab.test grafana.lab.test prometheus.lab.test jupyter.lab.test feast.lab.test fraud-detector-feast.lab.test
"@
Add-Content -Path "$env:windir\System32\drivers\etc\hosts" -Value $h
```

### 3. Helm repos

```powershell
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add jetstack https://charts.jetstack.io
helm repo add external-secrets https://charts.external-secrets.io
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo add minio https://charts.min.io/
helm repo add hashicorp https://helm.releases.hashicorp.com
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add kedacore https://kedacore.github.io/charts
helm repo add jupyterhub https://hub.jupyter.org/helm-chart/
helm repo update
```

### 4. Bootstrap (ingress, certs, ESO, DNS)

```powershell
# nginx-ingress (pinned to control-plane node where Kind maps 80/443)
kubectl label node mlops-control-plane ingress-ready=true --overwrite
helm install ingress-nginx ingress-nginx/ingress-nginx -n ingress-nginx --create-namespace `
  -f bootstrap/ingress-nginx-values.yaml --timeout 3m

# cert-manager
helm install cert-manager jetstack/cert-manager -n cert-manager --create-namespace `
  -f bootstrap/cert-manager-values.yaml --timeout 3m

# mkcert CA → cert-manager ClusterIssuer
kubectl create secret tls mkcert-ca-secret -n cert-manager `
  --cert="$(mkcert -CAROOT)\rootCA.pem" --key="$(mkcert -CAROOT)\rootCA-key.pem"
kubectl apply -f bootstrap/mkcert-ca-clusterissuer.yaml

# CoreDNS split-horizon rewrite for *.lab.test
kubectl apply -f bootstrap/coredns-rewrite.yaml
kubectl rollout restart deployment coredns -n kube-system

# External Secrets Operator
helm install external-secrets external-secrets/external-secrets -n external-secrets --create-namespace `
  -f bootstrap/external-secrets-values.yaml --timeout 5m
```

### 5. Custom Airflow image

```powershell
cd images/airflow
docker build -t airflow-mlops:3.1.0 .
kind load docker-image airflow-mlops:3.1.0 --name mlops
cd ../..
```

### 6. Namespaces

```powershell
kubectl create namespace mlops
kubectl create namespace vault
```

### 7. PostgreSQL (auto-creates all DBs + vault/keycloak users)

```powershell
helm install postgresql bitnami/postgresql -n mlops -f components/postgresql/values.yaml --timeout 5m
```

### 8. MinIO

```powershell
helm install minio minio/minio -n mlops -f components/minio/values.yaml --timeout 5m
```

### 9. Vault

```powershell
# Vault's storage table (must exist before Vault starts)
$sql = @'
CREATE TABLE vault_kv_store (
  parent_path TEXT COLLATE "C" NOT NULL,
  path        TEXT COLLATE "C",
  key         TEXT COLLATE "C",
  value       BYTEA,
  CONSTRAINT pkey PRIMARY KEY (path, key)
);
CREATE INDEX parent_path_idx ON vault_kv_store (parent_path);
'@
$sql | kubectl exec -i -n mlops postgresql-0 -- env PGPASSWORD=vault-lab-pass psql -U vault -d vault

# Vault password file (gitignored, outside repo)
"postgresPassword: vault-lab-pass" | Out-File -Encoding utf8 C:\mlops-lab\vault-secrets.values.yaml

# Install Vault
helm install vault hashicorp/vault -n vault `
  -f components/vault/values.yaml -f C:\mlops-lab\vault-secrets.values.yaml --timeout 5m

# Vault needs permission to validate K8s SA tokens
kubectl create clusterrolebinding vault-token-reviewer `
  --clusterrole=system:auth-delegator --serviceaccount=vault:vault

# Initialize + unseal — SAVE the output to C:\mlops-lab\vault-keys.txt
kubectl exec -n vault vault-0 -- vault operator init -key-shares=1 -key-threshold=1
kubectl exec -n vault vault-0 -- vault operator unseal <UNSEAL-KEY>
```

### 10. Vault config — auth method, policies, roles, secrets

```powershell
kubectl exec -n vault vault-0 -- vault login <ROOT-TOKEN>
kubectl exec -n vault vault-0 -- vault secrets enable -path=secret -version=2 kv
kubectl exec -n vault vault-0 -- vault auth enable kubernetes
kubectl exec -n vault vault-0 -- vault write auth/kubernetes/config kubernetes_host="https://kubernetes.default.svc"

# Per-service policies + roles (least privilege)
'path "secret/data/airflow/*"  { capabilities = ["read"] }' | kubectl exec -i -n vault vault-0 -- vault policy write airflow-secrets -
'path "secret/data/keycloak/*" { capabilities = ["read"] }' | kubectl exec -i -n vault vault-0 -- vault policy write keycloak-secrets -
'path "secret/data/mlflow/*"   { capabilities = ["read"] }' | kubectl exec -i -n vault vault-0 -- vault policy write mlflow-secrets -
'path "secret/data/grafana/*"  { capabilities = ["read"] }' | kubectl exec -i -n vault vault-0 -- vault policy write grafana-secrets -
'path "secret/data/jupyterhub/*" { capabilities = ["read"] }' | kubectl exec -i -n vault vault-0 -- vault policy write jupyterhub-secrets -

kubectl exec -n vault vault-0 -- vault write auth/kubernetes/role/airflow-secrets-role  bound_service_account_names=eso-vault-reader   bound_service_account_namespaces=mlops    policies=airflow-secrets  ttl=24h
kubectl exec -n vault vault-0 -- vault write auth/kubernetes/role/keycloak-secrets-role bound_service_account_names=eso-keycloak-reader bound_service_account_namespaces=keycloak policies=keycloak-secrets ttl=24h
kubectl exec -n vault vault-0 -- vault write auth/kubernetes/role/mlflow-secrets-role   bound_service_account_names=eso-mlflow-reader   bound_service_account_namespaces=mlops    policies=mlflow-secrets   ttl=24h
kubectl exec -n vault vault-0 -- vault write auth/kubernetes/role/grafana-secrets-role  bound_service_account_names=eso-grafana-reader  bound_service_account_namespaces=monitoring policies=grafana-secrets ttl=24h
kubectl exec -n vault vault-0 -- vault write auth/kubernetes/role/jupyterhub-secrets-role bound_service_account_names=eso-jupyterhub-reader bound_service_account_namespaces=jupyterhub policies=jupyterhub-secrets ttl=24h

# Secrets (lab values — generate Fernet/webserver/cookie keys; see notes below)
kubectl exec -n vault vault-0 -- vault kv put secret/airflow/fernet-key value="<fernet>"
kubectl exec -n vault vault-0 -- vault kv put secret/airflow/webserver-secret value="<random>"
kubectl exec -n vault vault-0 -- vault kv put secret/airflow/db password="mlops-lab-123"
kubectl exec -n vault vault-0 -- vault kv put secret/airflow/minio conn-uri="aws://mlops-admin:mlops-minio-123@?endpoint_url=http%3A%2F%2Fminio.mlops.svc.cluster.local%3A9000"
kubectl exec -n vault vault-0 -- vault kv put secret/airflow/oidc-client-secret value="<keycloak airflow client secret>"

kubectl exec -n vault vault-0 -- vault kv put secret/keycloak/admin password="keycloak-admin-lab-pass"
kubectl exec -n vault vault-0 -- vault kv put secret/keycloak/db password="keycloak-lab-pass"

kubectl exec -n vault vault-0 -- vault kv put secret/mlflow/oidc-client-secret value="<keycloak mlflow client secret>"
kubectl exec -n vault vault-0 -- vault kv put secret/mlflow/oauth2-proxy-cookie-secret value="<32-byte cookie secret>"

kubectl exec -n vault vault-0 -- vault kv put secret/grafana/admin password="grafana-admin-lab-pass"
kubectl exec -n vault vault-0 -- vault kv put secret/grafana/oidc-client-secret value="<keycloak grafana client secret>"

kubectl exec -n vault vault-0 -- vault kv put secret/jupyterhub/db password="jupyterhub-lab-pass"
kubectl exec -n vault vault-0 -- vault kv put secret/jupyterhub/oidc-client-secret value="<keycloak jupyterhub client secret>"
kubectl exec -n vault vault-0 -- vault kv put secret/jupyterhub/minio access-key="mlops-admin" secret-key="mlops-minio-123"
```

Generate the random secrets:
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"   # airflow fernet
python -c "import secrets; print(secrets.token_urlsafe(48))"                                 # airflow webserver
python -c "import secrets; print(secrets.token_urlsafe(24))"                                 # cookie (32 chars, no '=')
```
The two `<keycloak ... client secret>` values come from step 12 (created when Keycloak clients are made) — write them to Vault after the realm is imported, then deploy MLflow/Airflow.

### 11. Keycloak (wrapper chart)

```powershell
helm dependency build charts/keycloak
helm install keycloak charts/keycloak -n keycloak --timeout 10m
```

### 12. Keycloak realm

Import `charts/keycloak/realm/mlops-lab-realm.json` via the admin UI (https://keycloak.lab.test → Realm → Create → import), OR wire `keycloakConfigCli` for auto-import. The realm contains the `airflow` + `mlflow` OIDC clients, the `mlops-admins/engineers/viewers` groups, and the group→role mappers. After import, regenerate/copy each client's secret from **Credentials** into Vault (the two `oidc-client-secret` entries in step 10).

For Grafana (step 14), also create a **`grafana`** confidential client: redirect URI `https://grafana.lab.test/login/generic_oauth`, web origin `https://grafana.lab.test`, plus a **Group Membership** mapper (claim name `groups`, full path off). Copy its secret into Vault at `secret/grafana/oidc-client-secret` (step 10). Click-path in `exercises/model-monitoring-scaling/README.md`.

For JupyterHub (step 15), also create a **`jupyterhub`** confidential client: redirect URI `https://jupyter.lab.test/hub/oauth_callback`, web origin `https://jupyter.lab.test`, plus the same **Group Membership** mapper. Copy its secret into Vault at `secret/jupyterhub/oidc-client-secret` (step 10). Click-path in `exercises/jupyterhub-workspace/README.md`.

### 13. MLflow + Airflow (wrapper charts)

```powershell
helm dependency build charts/mlflow
helm install mlflow charts/mlflow -n mlops --timeout 10m

helm dependency build charts/airflow
helm install airflow charts/airflow -n mlops --timeout 10m
```

### 14. Observability & autoscaling

```powershell
# Metrics + Grafana (SSO needs the Vault grafana secrets + Keycloak grafana client above)
helm dependency build charts/kube-prometheus-stack
helm install kube-prometheus-stack charts/kube-prometheus-stack -n monitoring --create-namespace --timeout 10m

# Logs (Loki SingleBinary + Promtail DaemonSet) → same Grafana
helm install loki grafana/loki --version 7.0.0 -n monitoring -f components/loki/values.yaml --timeout 5m
helm install promtail grafana/promtail --version 6.17.1 -n monitoring -f components/promtail/values.yaml --timeout 5m
kubectl apply -f components/loki/grafana-datasource.yaml

# Autoscaling (KEDA — for the model-monitoring-scaling exercise)
helm install keda kedacore/keda --version 2.19.0 -n keda --create-namespace --timeout 5m
```

> ingress-nginx Prometheus metrics (the always-on signal for KEDA scale-to-zero) are enabled
> by `bootstrap/ingress-nginx-values.yaml` in step 4 — no extra action needed.

### 15. JupyterHub (wrapper chart) — multi-user notebook workspace

Needs the Vault `jupyterhub/*` secrets + the Keycloak `jupyterhub` client (above), and
the `jupyterhub` user + DB in PostgreSQL (the platform's initdb creates it on a fresh
build; on an existing install, create manually with `psql`).

```powershell
# 1. Build + load the custom single-user image (jupyter/scipy-notebook + lab toolkit)
docker build -t jupyter-mlops:0.1 images/jupyter
kind load docker-image jupyter-mlops:0.1 --name mlops

# 2. Helm install the wrapper (creates the jupyterhub namespace)
helm dependency build charts/jupyterhub
helm install jupyterhub charts/jupyterhub -n jupyterhub --create-namespace --timeout 10m

# 3. Wait for Hub + Proxy
kubectl rollout status deploy/hub   -n jupyterhub --timeout=240s
kubectl rollout status deploy/proxy -n jupyterhub --timeout=120s
```

Open https://jupyter.lab.test → "Sign in with Keycloak" → user pod spawns with a
1Gi per-user PVC. First spawn takes ~30-60s.

### 16. Feast feature store (wrapper charts + dedicated Git repo)

Needs the Vault `feast/*` secrets (MinIO creds + Redis password), the `feast-offline`
MinIO bucket, and a separate GitHub repo for the feature catalog
(`asafwat/feast-feature-repo`). See [exercises/feast-feature-store/README.md](../exercises/feast-feature-store/README.md)
for the full walkthrough — this is the abridged platform-deploy view.

```powershell
# 1. Vault prereqs
vault kv put secret/feast/minio access-key=mlops-admin secret-key=mlops-minio-123
vault kv put secret/feast/redis password=$(openssl rand -hex 16)
vault policy write feast-secrets - <<< 'path "secret/data/feast/*" { capabilities = ["read"] }'
vault write auth/kubernetes/role/feast-secrets-role `
  bound_service_account_names=eso-feast-reader,eso-redis-reader `
  bound_service_account_namespaces=feast policies=feast-secrets ttl=24h

# 2. MinIO bucket
mc mb local/feast-offline

# 3. Build + load the Feast image (Feast SDK + sklearn + mlflow-skinny + s3fs)
docker build -f exercises/feast-feature-store/feast-server/Dockerfile `
  -t feast-feature-server:0.7 exercises/feast-feature-store
kind load docker-image feast-feature-server:0.7 --name mlops

# 4. Create the dedicated GitHub repo and push the catalog (one-time)
gh repo create asafwat/feast-feature-repo --public
git -C exercises/feast-feature-store/feast-feature-repo init -b main
git -C exercises/feast-feature-store/feast-feature-repo add .
git -C exercises/feast-feature-store/feast-feature-repo commit -m "initial catalog"
git -C exercises/feast-feature-store/feast-feature-repo remote add origin `
  https://github.com/asafwat/feast-feature-repo.git
git -C exercises/feast-feature-store/feast-feature-repo push -u origin main

# 5. Generate + upload offline parquet
python exercises/feast-feature-store/generate_data.py

# 6. Deploy Redis (online store) + Feast Feature Server
helm dependency build charts/redis
helm install redis charts/redis -n feast --create-namespace --timeout 5m
helm install feast charts/feast -n feast --timeout 5m

# 7. Push the two Feast DAGs to the airflow-etl-pipelines repo, then trigger
#    `feast_apply` once via the Airflow UI to populate the registry. The
#    Feature Server pod CrashLoops until apply runs the first time (by design).
#    Then trigger `feast_feature_pipeline` to materialize features into Redis
#    and train the model.

# 8. Build + load the KServe transformer + deploy the InferenceService
docker build -f exercises/feast-feature-store/transformer/Dockerfile `
  -t feast-transformer:0.2 exercises/feast-feature-store
kind load docker-image feast-transformer:0.2 --name mlops
kubectl apply -f exercises/feast-feature-store/inference-service.yaml
```

Open `https://feast.lab.test/get-online-features` for the HTTP feature API. Predictions:
`POST http://fraud-detector-feast.lab.test/v1/models/fraud-detector-feast:predict` with
`{"instances": [{"user_id": "u_000001"}]}`.

### 17. Verify

```powershell
kubectl get pods -A | Select-String "mlops|vault|keycloak|ingress|cert-manager|external-secrets|monitoring|keda|jupyterhub|feast"
kubectl get externalsecret -A
kubectl get certificate -A
```

---

## Access

| Service | URL | Auth |
|---------|-----|------|
| Airflow | https://airflow.lab.test | Keycloak SSO (admin → Admin role) |
| MLflow | https://mlflow.lab.test | Keycloak SSO (via oauth2-proxy) |
| Keycloak | https://keycloak.lab.test | `admin` / `keycloak-admin-lab-pass` |
| MinIO console | https://minio.lab.test | `mlops-admin` / `mlops-minio-123` |
| MinIO S3 API | https://minio-api.lab.test | access keys |
| Vault | https://vault.lab.test | root token (see `C:\mlops-lab\vault-keys.txt`) |
| Grafana | https://grafana.lab.test | Keycloak SSO (admin → Grafana Admin) |
| Prometheus | https://prometheus.lab.test | none (unauthenticated, in-cluster) |
| JupyterHub | https://jupyter.lab.test | Keycloak SSO (groups → Hub admin/regular) |

All certs are mkcert-signed → trusted by your browser, no warnings.

---

## Credentials (lab only)

| Where | User | Password |
|-------|------|----------|
| PostgreSQL superuser | `postgres` | `mlops-lab-123` |
| PostgreSQL app user | `mlops` | `mlops-lab-123` |
| PostgreSQL vault user | `vault` | `vault-lab-pass` |
| PostgreSQL keycloak user | `keycloak` | `keycloak-lab-pass` |
| PostgreSQL jupyterhub user | `jupyterhub` | `jupyterhub-lab-pass` |
| MinIO | `mlops-admin` | `mlops-minio-123` |
| Keycloak admin | `admin` | `keycloak-admin-lab-pass` |
| Grafana admin (break-glass) | `admin` | `grafana-admin-lab-pass` |
| Keycloak test users | `ahmed-admin` / `user1-viewer` | set during realm setup |

---

## Restart recovery

After a Docker/cluster restart, **Vault comes up sealed** (data persists in Postgres, master key was in memory). Unseal it — everything else recovers automatically:

```powershell
kubectl exec -n vault vault-0 -- vault operator unseal <UNSEAL-KEY>
```

---

## Repo layout

```
mlops-lab-platform/
├── README.md
├── kind/                       cluster.yaml, local-path-config.yaml
├── bootstrap/                  ingress-nginx, cert-manager, ESO values + clusterissuer + coredns
├── images/airflow/             custom Airflow image (sklearn, mlflow, pandas, boto3)
├── images/jupyter/             custom JupyterLab image (jupyter/scipy-notebook + mlflow, boto3, dvc[s3], s3fs)
├── components/                 plain charts (upstream chart + values)
│   ├── postgresql/values.yaml
│   ├── minio/values.yaml
│   ├── vault/values.yaml
│   ├── loki/        (values.yaml + grafana-datasource.yaml)
│   └── promtail/values.yaml
└── charts/                     wrapper charts (upstream subchart + ESO/glue templates)
    ├── airflow/
    ├── keycloak/   (+ realm/mlops-lab-realm.json)
    ├── kube-prometheus-stack/  (Grafana SSO via ESO + Keycloak)
    ├── jupyterhub/             (Z2JH + ESO + Keycloak; per-user PVCs)
    └── mlflow/
```

**Wrapper vs plain:** components with ESO/glue (airflow, keycloak, mlflow, kube-prometheus-stack, jupyterhub) are wrapper charts that bundle their ExternalSecret + ClusterSecretStore + ServiceAccount. Components with no glue (postgresql, vault, minio, loki, promtail) are the upstream chart + a values file. This split is intentional and maps 1:1 to future ArgoCD Applications.

---

## Cleanup

```powershell
helm uninstall airflow mlflow minio postgresql -n mlops
helm uninstall kube-prometheus-stack loki promtail -n monitoring
helm uninstall keda -n keda
helm uninstall jupyterhub -n jupyterhub
helm uninstall keycloak -n keycloak
helm uninstall vault -n vault
helm uninstall external-secrets -n external-secrets
helm uninstall cert-manager -n cert-manager
helm uninstall ingress-nginx -n ingress-nginx
kind delete cluster --name mlops
Remove-Item -Recurse -Force C:\mlops-lab\storage
```

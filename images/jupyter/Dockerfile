# Custom single-user image for JupyterHub — scipy-notebook base + MLOps lab toolkit.
#
# Base (jupyter/scipy-notebook) already ships JupyterLab, ipykernel, numpy, pandas,
# scikit-learn, scipy, matplotlib, seaborn, and the jupyterhub client lib needed by
# KubeSpawner. We add only the lab-specific deps on top:
#   * mlflow   — to log experiments / fetch models from the in-cluster MLflow
#   * boto3    — direct S3 (MinIO) access from notebooks
#   * dvc[s3]  — pull versioned datasets from MinIO
#   * s3fs     — fsspec-style s3:// URIs in pandas etc.
#
# Runs as the standard jovyan user (UID 1000) — already non-root.
#
# Note on Feast: the Feast Python SDK is intentionally NOT installed here. Its
# transitive deps (boto3==1.38.27 and fsspec<=2024.9.0 via feast[aws]) conflict
# with dvc[s3]==3.55.2 (boto3==1.35.40, s3fs>=2024.12.0). Reconciling them
# requires a second isolated Python venv + a separately registered kernel,
# which adds significant image complexity for a small payoff (the canonical
# Feast workflow runs in Airflow DAGs, not JupyterHub). See the README of
# exercises/feast-feature-store/ for the two access patterns and how data
# scientists can talk to Feast from outside JupyterHub.
#
# Build + load:
#   cd mlops-lab-platform/images/jupyter
#   docker build -t jupyter-mlops:0.1 .
#   kind load docker-image jupyter-mlops:0.1 --name mlops

FROM jupyter/scipy-notebook:python-3.11

# COPY defaults to root:root; jupyter/* runs as jovyan (UID 1000, GID 100), and
# /tmp has the sticky bit, so an un-chowned file in /tmp can't be removed by
# jovyan later. --chown=1000:100 puts the file under jovyan so the cleanup `rm`
# works during the install layer.
COPY --chown=1000:100 requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

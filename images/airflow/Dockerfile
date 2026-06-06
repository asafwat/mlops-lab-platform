# Custom Airflow worker image for the MLOps lab.
#
# Extends apache/airflow:3.1.0 with the ML/data libraries our DAGs need.
# Built locally and loaded into the Kind cluster with `kind load docker-image`
# (no container registry required).
#
# Why a custom image instead of pip-installing per task:
#   1. ~30-60s task startup overhead avoided
#   2. Reproducible — every task uses the same exact dependency versions
#   3. Production pattern — every team at scale does this
#
# Build:
#   docker build -t airflow-mlops:3.1.0 .
#
# Load into Kind cluster:
#   kind load docker-image airflow-mlops:3.1.0 --name mlops

FROM apache/airflow:3.1.0

# Switch to non-root airflow user for pip install (security best practice)
USER airflow

# Install ML and data libraries.
# Versions pinned to compatible ranges; --no-cache-dir keeps image lean.
RUN pip install --no-cache-dir \
    "scikit-learn>=1.5,<2" \
    "pandas>=2,<3" \
    "numpy>=1.26,<3" \
    "mlflow>=3,<4" \
    "joblib>=1.3,<2" \
    "pyyaml>=6,<7" \
    "boto3>=1.34,<2"

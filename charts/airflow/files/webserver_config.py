"""
Airflow FAB webserver config — OIDC via Keycloak.

Mounted into the api-server pod at /opt/airflow/webserver_config.py by the
wrapper chart. The client_secret is injected via the OIDC_CLIENT_SECRET env
var that maps to a K8s Secret synced from Vault by ESO.

Two URLs are NOT a typo:
  - authorize_url:    public URL the browser hits during login redirect
  - access_token_url: in-cluster URL the api-server pod uses for token exchange
This split exists because the browser sees localhost:8081 (via kubectl port-
forward) while the pod itself can only reach Keycloak via the K8s service.

We rely on FAB's built-in Keycloak handler (FAB >= 4.3) which automatically
extracts username/email/groups from the userinfo response — no custom security
manager needed. The handler appends `openid-connect/userinfo` to api_base_url,
so api_base_url ends at `/protocol/` (NOT `/protocol/openid-connect/`) to avoid
URL duplication.
"""

import os

from flask_appbuilder.const import AUTH_OAUTH

# ── Keycloak addresses ───────────────────────────────────────────────────────
# Browser-facing URL (TLS via nginx-ingress, mkcert-signed cert trusted in browser)
KEYCLOAK_FRONTEND_URL = "https://keycloak.lab.test"
# Backend URL — Airflow api-server pod hits this for token exchange + JWKS.
# Plain HTTP via in-cluster service so we skip TLS verification headaches.
KEYCLOAK_BACKEND_URL  = "http://keycloak.keycloak.svc.cluster.local"
REALM                 = "mlops-lab"
CLIENT_ID             = "airflow"
CLIENT_SECRET         = os.environ.get("OIDC_CLIENT_SECRET", "")

# ── Auth wiring ─────────────────────────────────────────────────────────────
AUTH_TYPE = AUTH_OAUTH

# Auto-create a local Airflow user record on first OIDC login.
AUTH_USER_REGISTRATION = True
# Default role for newly auto-registered users (overridden by AUTH_ROLES_MAPPING below).
AUTH_USER_REGISTRATION_ROLE = "Public"
# Re-sync each user's roles from Keycloak groups on every login.
AUTH_ROLES_SYNC_AT_LOGIN = True

# Keycloak group → Airflow role(s)
AUTH_ROLES_MAPPING = {
    "mlops-admins":    ["Admin"],
    "mlops-engineers": ["Op"],
    "mlops-viewers":   ["Viewer"],
}

OAUTH_PROVIDERS = [
    {
        "name": "keycloak",
        "icon": "fa-key",
        "token_key": "access_token",
        "remote_app": {
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            # api_base_url ends at /protocol/ — FAB's built-in handler appends
            # "openid-connect/userinfo". Don't include /openid-connect/ here
            # or you get the URL doubled.
            "api_base_url":     f"{KEYCLOAK_BACKEND_URL}/realms/{REALM}/protocol/",
            "access_token_url": f"{KEYCLOAK_BACKEND_URL}/realms/{REALM}/protocol/openid-connect/token",
            "authorize_url":    f"{KEYCLOAK_FRONTEND_URL}/realms/{REALM}/protocol/openid-connect/auth",
            "jwks_uri":         f"{KEYCLOAK_BACKEND_URL}/realms/{REALM}/protocol/openid-connect/certs",
            "request_token_url": None,
            "client_kwargs": {"scope": "openid email profile"},
        },
    }
]

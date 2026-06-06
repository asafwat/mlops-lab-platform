{{- define "feast.fullname" -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "feast.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end -}}

{{- define "feast.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/*
Common env vars Feast needs (Redis password + MinIO creds + endpoints).
The Deployment uses this for `feast serve`; the Airflow `feast_apply` and
`materialize` tasks (KubernetesPodOperator, see exercises/feast-feature-store/)
construct equivalent env vars in Python to match.
*/}}
{{- define "feast.env" -}}
- name: REDIS_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ .Values.redis.authSecretName }}
      key:  {{ .Values.redis.authSecretKey }}
- name: AWS_ACCESS_KEY_ID
  valueFrom:
    secretKeyRef:
      name: feast-minio-creds
      key: access-key
- name: AWS_SECRET_ACCESS_KEY
  valueFrom:
    secretKeyRef:
      name: feast-minio-creds
      key: secret-key
- name: AWS_ENDPOINT_URL
  value: {{ .Values.minio.endpointUrl | quote }}
- name: AWS_ENDPOINT_URL_S3
  value: {{ .Values.minio.endpointUrl | quote }}
- name: AWS_DEFAULT_REGION
  value: {{ .Values.minio.region | quote }}
- name: FEAST_USAGE
  value: "false"
{{- end -}}

#!/usr/bin/env bash
# One-time setup: let the Collector sidecar write metrics and traces to Google Cloud.
# Run in Cloud Shell after your GKE cluster exists. Autopilot clusters have Workload
# Identity enabled already; for Standard clusters enable it on the cluster and node pool.
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?set PROJECT_ID}"
NAMESPACE="${NAMESPACE:-default}"
KSA="iris-api-ksa"          # Kubernetes service account (k8s/serviceaccount.yaml)
GSA="otel-collector"        # Google service account created below

gcloud services enable monitoring.googleapis.com cloudtrace.googleapis.com logging.googleapis.com \
  --project "$PROJECT_ID"

gcloud iam service-accounts create "$GSA" --project "$PROJECT_ID" \
  --display-name "OpenTelemetry Collector" || true   # ignore "already exists"

for ROLE in roles/monitoring.metricWriter roles/cloudtrace.agent; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member "serviceAccount:${GSA}@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role "$ROLE" --condition=None
done

# Allow the Kubernetes service account to act as the Google service account.
gcloud iam service-accounts add-iam-policy-binding "${GSA}@${PROJECT_ID}.iam.gserviceaccount.com" \
  --project "$PROJECT_ID" \
  --role roles/iam.workloadIdentityUser \
  --member "serviceAccount:${PROJECT_ID}.svc.id.goog[${NAMESPACE}/${KSA}]"

echo "Done. Now set PROJECT_ID in k8s/serviceaccount.yaml and apply it."

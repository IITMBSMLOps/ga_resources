# Week 7 Supplementary — Custom Telemetry with OpenTelemetry

Starter resources for the optional Week 7 supplementary assignment: instrument the IRIS
API with OpenTelemetry, run an OpenTelemetry Collector as a sidecar on GKE, and turn your
own metrics, traces and logs into Cloud Monitoring dashboards and alerts.

OpenTelemetry is not covered in the lectures, so this README also lists what to read for
each task. Start with **"Read first"**; the rest is for when you reach that task.

## What is in this branch

| Path | What it is | Status |
|---|---|---|
| `app/main.py` | IRIS FastAPI app with OpenTelemetry set up, and one worked example each of a metric, a span and a trace-linked log line | Complete the `TODO`s (Tasks 1, 2, 6) |
| `app/train.py` | Trains the IRIS model and writes `model.joblib` | Ready |
| `otel/otel-collector-local.yaml` | Collector for local runs: prints everything it receives | Ready |
| `otel/otel-collector-config.yaml` | Collector for the GKE sidecar | Complete the `TODO`s (Task 3) |
| `docker-compose.yaml` | Runs the app + local Collector on your machine | Ready |
| `k8s/` | Deployment with the Collector sidecar, Service, ServiceAccount | Fill in your image and project |
| `scripts/setup_workload_identity.sh` | Grants the Collector permission to write to Cloud Monitoring and Cloud Trace | Ready |
| `scripts/traffic.py` | Traffic generator (normal phase done) | Complete the `TODO`s (Task 5) |
| `monitoring/dashboard.json` | Cloud Monitoring dashboard with one worked PromQL chart | Add the remaining charts (Task 4) |
| `monitoring/alert-policy.json` | Alert policy skeleton | Write the PromQL condition (Task 4) |
| `telemetry.md` | Template for your written answers | Fill in (Tasks 1, 6, 7) |

## Step 1 — Run it locally first (free)

See your telemetry before touching GCP. You need Python 3.11 and Docker.

```bash
pip install -r app/requirements.txt
python app/train.py && mv model.joblib app/
docker compose up --build
# in another terminal
python scripts/traffic.py --url http://localhost:8200 --phase normal --n 50
docker compose logs otel-collector | less
```

The Collector log shows every metric data point and span your app sends. Each time you
finish a `TODO` in `app/main.py`, run this again and check that the new metric or span
appears with the attributes you expect.

## Step 2 — Deploy to GKE with the Collector sidecar

```bash
export PROJECT_ID=<your-project>
bash scripts/setup_workload_identity.sh              # once per project
# set PROJECT_ID in k8s/serviceaccount.yaml and k8s/deployment.yaml, and your image name
kubectl apply -f k8s/serviceaccount.yaml
kubectl create configmap otel-collector-config --from-file=otel/otel-collector-config.yaml \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl logs deploy/iris-api -c otel-collector      # the Collector's own log
```

After changing the Collector config, re-run the `configmap` command and restart the Pods:
`kubectl rollout restart deploy/iris-api`.

In **Metrics Explorer**, switch to **PromQL** and confirm the exact names your metrics
received (for example `iris_predictions_total`) before building the dashboard:
Prometheus naming can add suffixes to counters and histograms.

## Step 3 — Dashboard and alert as code

```bash
gcloud monitoring dashboards create --config-from-file=monitoring/dashboard.json
gcloud alpha monitoring policies create --policy-from-file=monitoring/alert-policy.json
```

## Learning resources

### Read first (about 1 hour)
- [OpenTelemetry concepts](https://opentelemetry.io/docs/concepts/): signals, instrumentation, the Collector
- [Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) and [Traces](https://opentelemetry.io/docs/concepts/signals/traces/): instruments, attributes, spans
- [Python getting started](https://opentelemetry.io/docs/languages/python/getting-started/)
- [Collector overview](https://opentelemetry.io/docs/collector/)

### Tasks 1–2 — designing and instrumenting
- [Python instrumentation guide](https://opentelemetry.io/docs/languages/python/instrumentation/): counters, histograms, up-down counters, spans, Views
- [Prometheus: histograms and summaries](https://prometheus.io/docs/practices/histograms/): why bucket boundaries matter, and how percentiles are computed
- [Prometheus: metric and label naming](https://prometheus.io/docs/practices/naming/): includes the label cardinality warning
- [Cloud Logging: structured logging](https://cloud.google.com/logging/docs/structured-logging): the special JSON fields (`severity`, `logging.googleapis.com/trace`)

### Task 3 — the Collector on GKE
- [Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, pipelines
- [Collector deployment patterns](https://opentelemetry.io/docs/collector/deployment/): [agent](https://opentelemetry.io/docs/collector/deployment/agent/) and [gateway](https://opentelemetry.io/docs/collector/deployment/gateway/)
- [Google: Get started with the OpenTelemetry Collector](https://cloud.google.com/stackdriver/docs/managed-prometheus/setup-otel) (Managed Service for Prometheus)
- [Google: Deploy the Google-built OpenTelemetry Collector on GKE](https://cloud.google.com/stackdriver/docs/instrumentation/opentelemetry-collector-gke)
- Exporter references: [googlemanagedprometheus](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/googlemanagedprometheusexporter), [googlecloud](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/googlecloudexporter), [attributes processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [Workload Identity on GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity)

### Task 4 — dashboards and alerts
- [PromQL in Cloud Monitoring](https://cloud.google.com/monitoring/promql) and [Prometheus query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Dashboards as JSON](https://cloud.google.com/monitoring/dashboards/api-dashboard)
- [PromQL alert policies](https://cloud.google.com/monitoring/promql/create-promql-alerts-console) and [policies in JSON](https://cloud.google.com/monitoring/alerts/policies-in-json)

### Tasks 5–6 — traces, logs and log-based metrics
- [Cloud Trace with OpenTelemetry (Python)](https://cloud.google.com/trace/docs/setup/python-ot)
- [Log-based metrics](https://cloud.google.com/logging/docs/logs-based-metrics)

### Task 7 — telemetry in complex systems
- [Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) and the [W3C Trace Context](https://www.w3.org/TR/trace-context/) standard (`traceparent`)
- [Google Cloud instrumentation overview](https://cloud.google.com/stackdriver/docs/instrumentation/overview)
- Sending the same data to a vendor: [Datadog and OpenTelemetry](https://docs.datadoghq.com/opentelemetry/), [Datadog exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/datadogexporter)

## Cost and clean-up

GKE, Managed Service for Prometheus and Cloud Trace bill by usage. A few hundred test
requests cost very little, but keep metric attributes bounded and delete what you
created when you are done:

```bash
kubectl delete -f k8s/
gcloud container clusters delete <cluster> --region <region>   # or scale the node pool to 0
```

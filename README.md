# Week 7 Supplementary — Custom Telemetry with OpenTelemetry

Starter resources for the optional Week 7 supplementary assignment: add three simple
metrics and a trace to the IRIS API, run an OpenTelemetry Collector as a sidecar on GKE,
and watch your own metrics change in Google Cloud.

OpenTelemetry is not covered in the lectures, so this README also lists what to read.
Start with **"Read first"**; the rest is for when you reach that task.

## The three metrics

| Metric | Type | What it counts | In the starter |
|---|---|---|---|
| `iris_predictions_total` | Counter, label `species` | +1 after every prediction, labelled setosa / versicolor / virginica | Done (worked example) |
| `iris_errors_total` | Counter, no labels | +1 for every rejected request (missing field, or text instead of a number) | TODO |
| `iris_petal_length_cm` | Histogram, no labels | The `petal_length` value of every valid request; sum ÷ count = the average | TODO |

Plus one span per request with `request_id` (done) and `species` (TODO) attributes.

## What is in this branch

| Path | What it is | Status |
|---|---|---|
| `app/main.py` | IRIS FastAPI app with OpenTelemetry set up and metric 1 done | Complete the `TODO`s (Task 1) |
| `app/train.py` | Trains the IRIS model and writes `model.joblib` | Ready |
| `otel/otel-collector-local.yaml` | Collector for local runs: prints everything it receives | Ready |
| `otel/otel-collector-config.yaml` | Collector for the GKE sidecar | Complete the `TODO`s (Task 2) |
| `docker-compose.yaml` | Runs the app + local Collector on your machine | Ready |
| `k8s/` | Deployment with the Collector sidecar, Service, ServiceAccount | Fill in your image and project |
| `scripts/setup_workload_identity.sh` | Grants the Collector permission to write to Cloud Monitoring and Cloud Trace | Ready |
| `scripts/traffic.py` | Sends normal, shifted and invalid traffic | Ready (Task 3) |
| `monitoring/dashboard.json` | Dashboard with the first chart done | Optional: add the other two charts (Task 4) |
| `monitoring/alert-policy.json` | Alert policy skeleton | Optional: write the PromQL condition (Task 4) |

## Step 1 — Run it locally first (free)

See your telemetry before touching GCP. You need Python 3.11 and Docker.

```bash
pip install -r app/requirements.txt
python app/train.py && mv model.joblib app/
docker compose up --build
# in another terminal
python scripts/traffic.py --url http://localhost:8200 --phase normal  --n 50
python scripts/traffic.py --url http://localhost:8200 --phase invalid --n 10
docker compose logs otel-collector | less
```

The Collector log prints every metric and span your app sends. After each `TODO` in
`app/main.py`, rebuild (`docker compose up --build`), send traffic again, and check the
log: you should find `iris_predictions_total`, `iris_errors_total` and
`iris_petal_length_cm`, and spans with `request_id` and `species` attributes.

## Step 2 — Deploy to GKE with the Collector sidecar

```bash
export PROJECT_ID=<your-project>
bash scripts/setup_workload_identity.sh              # once per project
# set PROJECT_ID in k8s/serviceaccount.yaml, and your image in k8s/deployment.yaml
kubectl apply -f k8s/serviceaccount.yaml
kubectl create configmap otel-collector-config --from-file=otel/otel-collector-config.yaml \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl logs deploy/iris-api -c otel-collector      # the Collector's own log
```

Put these steps in your existing GitHub Actions CD workflow, as the assignment asks.
After changing the Collector config, re-run the `configmap` command and restart the Pods:
`kubectl rollout restart deploy/iris-api`.

## Step 3 — Send traffic and chart it

```bash
python scripts/traffic.py --url http://<EXTERNAL_IP> --phase normal  --n 300
python scripts/traffic.py --url http://<EXTERNAL_IP> --phase shifted --n 300
python scripts/traffic.py --url http://<EXTERNAL_IP> --phase invalid --n 100
```

In **Metrics Explorer**, switch to **PromQL** and chart:

```promql
# Predictions per minute, one line per species
sum by (species) (rate(iris_predictions_total[1m])) * 60

# Rejected requests per minute
sum(rate(iris_errors_total[1m])) * 60

# Average petal length sent (sum / count over the last minute)
sum(rate(iris_petal_length_cm_sum[1m])) / sum(rate(iris_petal_length_cm_count[1m]))
```

New metrics take a minute or two to appear. Type `iris_` in the PromQL editor and let it
autocomplete the exact names, because the exporter may add a suffix.

## Step 4 (optional) — Dashboard and alert as code

```bash
gcloud monitoring dashboards create --config-from-file=monitoring/dashboard.json
gcloud alpha monitoring policies create --policy-from-file=monitoring/alert-policy.json
```

## Learning resources

### Read first (about 1 hour)
- [OpenTelemetry concepts](https://opentelemetry.io/docs/concepts/): signals, instrumentation, the Collector
- [Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) and [Traces](https://opentelemetry.io/docs/concepts/signals/traces/): counters, histograms, spans
- [Python getting started](https://opentelemetry.io/docs/languages/python/getting-started/)

### Task 1 — instrumenting the API
- [Python instrumentation guide](https://opentelemetry.io/docs/languages/python/instrumentation/): creating counters, histograms and spans
- [FastAPI: handling errors](https://fastapi.tiangolo.com/tutorial/handling-errors/): the `RequestValidationError` handler used for `iris_errors_total`

### Task 2 — the Collector on GKE
- [Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, pipelines
- [Google: Get started with the OpenTelemetry Collector](https://cloud.google.com/stackdriver/docs/managed-prometheus/setup-otel) (Managed Service for Prometheus)
- Exporter references: [googlemanagedprometheus](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/googlemanagedprometheusexporter), [googlecloud](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/googlecloudexporter)
- [Workload Identity on GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity)

### Task 3 — charts and traces
- [PromQL in Cloud Monitoring](https://cloud.google.com/monitoring/promql) and [the rate() function](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate)
- [Cloud Trace overview](https://cloud.google.com/trace/docs/overview)

### Task 4 (optional) — dashboards and alerts
- [Dashboards as JSON](https://cloud.google.com/monitoring/dashboards/api-dashboard)
- [PromQL alert policies](https://cloud.google.com/monitoring/promql/create-promql-alerts-console)

## Cost and clean-up

GKE, Managed Service for Prometheus and Cloud Trace bill by usage. A few hundred test
requests cost very little, but delete what you created when you are done:

```bash
kubectl delete -f k8s/
gcloud container clusters delete <cluster> --region <region>   # or scale the node pool to 0
```

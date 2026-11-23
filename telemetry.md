# Telemetry Design — IRIS API

## 1. The telemetry contract (Task 1)

| Metric | Instrument | Attributes | Question it answers |
|---|---|---|---|
| `iris_predictions_total` | Counter | `predicted_class`, `model_version` | |
| `iris_prediction_confidence` | Histogram | `predicted_class` | |
| `iris_feature_value` | Histogram | `feature` | |
| `iris_invalid_requests_total` | Counter | `reason` | |
| `iris_inflight_requests` | UpDownCounter | — | |

**Why `request_id` belongs on spans and logs but never on a metric:**

## 2. Log-based metric vs code-emitted metric (Task 6)

| | Log-based metric | Code-emitted metric |
|---|---|---|
| Setup effort | | |
| Cost at high request volume | | |
| Delay | | |
| What it can express | | |

**When I would choose each:**

## 3. Telemetry in a complex system (Task 7, optional)

- How trace context propagates across the API, feature service and model server:
- Collector pattern I would run (sidecar / node agent / gateway) and why:
- Where I would apply sampling and redaction:
- How the same telemetry would also reach Datadog or another vendor:

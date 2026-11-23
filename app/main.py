"""IRIS prediction API instrumented with OpenTelemetry (starter).

What is already done for you
  * OpenTelemetry providers for metrics and traces, exporting OTLP to the
    Collector sidecar on localhost:4317 (no Google-specific code in the app).
  * ONE worked example of each signal:
      - metric : iris_predictions_total (Counter)
      - trace  : a "predict" span with attributes
      - log    : one structured JSON line per request, linked to its trace
  * A metrics View showing how to set histogram bucket boundaries.

What you build (see the TODOs)
  * The remaining metrics of the telemetry contract (Task 1).
  * The "preprocess" span and the full request span tree (Task 2).
  * The low-confidence log event (Task 6).
"""

import json
import logging
import os
import sys
import time
import uuid

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

MODEL_PATH = os.getenv("MODEL_PATH", "model.joblib")
MODEL_VERSION = os.getenv("MODEL_VERSION", "v1")
OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
GCP_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "")  # used to build the Cloud Logging trace field
FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]

# ---------------------------------------------------------------------------
# OpenTelemetry setup
# ---------------------------------------------------------------------------
resource = Resource.create({"service.name": "iris-api", "service.version": MODEL_VERSION})

# Traces -> Collector (OTLP/gRPC)
tracer_provider = TracerProvider(resource=resource)
tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=OTLP_ENDPOINT, insecure=True)))
trace.set_tracer_provider(tracer_provider)
tracer = trace.get_tracer("iris-api")

# Metrics -> Collector (OTLP/gRPC), exported every 10 s.
# A View changes how an instrument is aggregated. The default histogram buckets are
# built for latency in milliseconds (0, 5, 10, 25, ... 10000), so values between 0 and 1
# would all land in one bucket. This View gives the confidence histogram useful buckets.
confidence_view = View(
    instrument_name="iris_prediction_confidence",
    aggregation=ExplicitBucketHistogramAggregation(
        boundaries=[0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]
    ),
)
# TODO (Task 2): add a View for iris_feature_value with boundaries that suit IRIS
#                measurements in cm (roughly 0 to 8).
meter_provider = MeterProvider(
    resource=resource,
    metric_readers=[PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=OTLP_ENDPOINT, insecure=True), export_interval_millis=10_000)],
    views=[confidence_view],
)
metrics.set_meter_provider(meter_provider)
meter = metrics.get_meter("iris-api")

# ---------------------------------------------------------------------------
# Metrics: the telemetry contract (Task 1)
# ---------------------------------------------------------------------------
# Worked example: a Counter with two bounded attributes.
predictions_total = meter.create_counter(
    "iris_predictions_total",
    description="Predictions served, by predicted class and model version",
)

# TODO (Task 1): create the remaining instruments with exactly these names:
#   iris_prediction_confidence   Histogram      attribute: predicted_class
#   iris_feature_value           Histogram      attribute: feature
#   iris_invalid_requests_total  Counter        attribute: reason
#   iris_inflight_requests       UpDownCounter  (no attributes)
# Hint: meter.create_histogram(...), meter.create_up_down_counter(...)

# ---------------------------------------------------------------------------
# Structured logging (one JSON object per line on stdout)
# ---------------------------------------------------------------------------
# GKE ships stdout to Cloud Logging. These special JSON keys are understood by it:
#   severity                         -> the log level shown in Logs Explorer
#   logging.googleapis.com/trace     -> "projects/<PROJECT>/traces/<TRACE_ID>"
#   logging.googleapis.com/spanId    -> the span ID (16 hex characters)
# With the trace fields set, Logs Explorer links each line to its trace in Cloud Trace.
logger = logging.getLogger("iris-api")
logger.setLevel(logging.INFO)
logger.addHandler(logging.StreamHandler(sys.stdout))
logger.propagate = False


def log_json(severity: str, **fields) -> None:
    """Write one structured log line linked to the current span."""
    ctx = trace.get_current_span().get_span_context()
    entry = {"severity": severity, **fields}
    if ctx.is_valid:
        trace_id = format(ctx.trace_id, "032x")
        entry["logging.googleapis.com/trace"] = (
            f"projects/{GCP_PROJECT}/traces/{trace_id}" if GCP_PROJECT else trace_id)
        entry["logging.googleapis.com/spanId"] = format(ctx.span_id, "016x")
    logger.info(json.dumps(entry))


# ---------------------------------------------------------------------------
# Model and API
# ---------------------------------------------------------------------------
model = joblib.load(MODEL_PATH)
app = FastAPI(title="IRIS Classifier API (OpenTelemetry)")


class IrisInput(BaseModel):
    sepal_length: float
    sepal_width: float
    petal_length: float
    petal_width: float


@app.get("/")
def root():
    return {"message": "IRIS Classifier API", "model_version": MODEL_VERSION}


@app.post("/predict")
def predict(data: IrisInput, request: Request):
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())

    # TODO (Task 1): count requests in flight (+1 now, -1 when the request finishes,
    #                also when it fails). Hint: try/finally.

    with tracer.start_as_current_span("predict_request") as root_span:
        root_span.set_attribute("request_id", request_id)
        root_span.set_attribute("model_version", MODEL_VERSION)

        # TODO (Task 2): wrap input validation and DataFrame building in a child span
        #                named "preprocess". Reject out-of-range input (e.g. negative
        #                values) with HTTP 422, counting it in iris_invalid_requests_total
        #                with a bounded "reason" attribute.
        # TODO (Task 1): record each input value in iris_feature_value
        #                (attribute feature=<name>).
        frame = pd.DataFrame([data.model_dump()])[FEATURES]

        # Worked example: a child span with attributes.
        start = time.perf_counter()
        with tracer.start_as_current_span("predict") as span:
            probabilities = model.predict_proba(frame)[0]
            best = int(probabilities.argmax())
            predicted_class = str(model.classes_[best])
            confidence = float(probabilities[best])
            span.set_attribute("predicted_class", predicted_class)
            span.set_attribute("confidence", confidence)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        # Worked example: a metric with bounded attributes. request_id is NOT an attribute
        # here: every distinct value would create a new time series (see telemetry.md).
        predictions_total.add(1, {"predicted_class": predicted_class, "model_version": MODEL_VERSION})

        # TODO (Task 1): record confidence in iris_prediction_confidence.
        # TODO (Task 6): when confidence < 0.7, also write a log line with
        #                "event": "low_confidence".

        # Worked example: one structured log line per request, linked to the trace.
        log_json("INFO", event="prediction", request_id=request_id, model_version=MODEL_VERSION,
                 predicted_class=predicted_class, confidence=round(confidence, 4),
                 latency_ms=latency_ms)

        return {
            "request_id": request_id,
            "model_version": MODEL_VERSION,
            "predicted_class": predicted_class,
            "probabilities": {str(c): round(float(p), 4) for c, p in zip(model.classes_, probabilities)},
        }


@app.on_event("shutdown")
def flush_telemetry():
    meter_provider.shutdown()
    tracer_provider.shutdown()

"""IRIS prediction API instrumented with OpenTelemetry (starter).

What is already done for you
  * OpenTelemetry set up for metrics and traces, sending OTLP to the Collector on
    localhost:4317. There is no Google-specific code in the app.
  * Metric 1 of 3, as a worked example: iris_predictions_total (Counter, label species).
  * One span per request with a request_id attribute.

What you build (search for TODO)
  * Metric 2: iris_errors_total     (Counter, no labels)
  * Metric 3: iris_petal_length_cm  (Histogram, no labels)
  * Add the predicted species to the span.
"""

import os
import uuid

import joblib
import pandas as pd
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

MODEL_PATH = os.getenv("MODEL_PATH", "model.joblib")
OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]

# ---------------------------------------------------------------------------
# OpenTelemetry setup (ready, no changes needed)
# ---------------------------------------------------------------------------
resource = Resource.create({"service.name": "iris-api"})

# Traces -> Collector over OTLP/gRPC
tracer_provider = TracerProvider(resource=resource)
tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=OTLP_ENDPOINT, insecure=True)))
trace.set_tracer_provider(tracer_provider)
tracer = trace.get_tracer("iris-api")

# Metrics -> Collector over OTLP/gRPC, sent every 10 seconds
meter_provider = MeterProvider(
    resource=resource,
    metric_readers=[PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=OTLP_ENDPOINT, insecure=True), export_interval_millis=10_000)],
)
metrics.set_meter_provider(meter_provider)
meter = metrics.get_meter("iris-api")

# ---------------------------------------------------------------------------
# The three metrics
# ---------------------------------------------------------------------------
# Metric 1 (worked example): a Counter is a running total. We add 1 after every
# prediction, with a "species" label so the chart shows one line per species.
predictions_total = meter.create_counter(
    "iris_predictions_total",
    description="Number of predictions, by predicted species",
)

# TODO (metric 2): create a Counter named "iris_errors_total" (no labels).
#   It counts requests the API rejects because a field is missing or not a number.
#   Hint: meter.create_counter(...), exactly like metric 1.

# TODO (metric 3): create a Histogram named "iris_petal_length_cm" (no labels).
#   It records the petal_length value of every valid request. The histogram keeps
#   the sum and the count of the values, so sum / count = the average petal length.
#   Hint: meter.create_histogram(...)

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


@app.exception_handler(RequestValidationError)
async def on_invalid_request(request: Request, exc: RequestValidationError):
    """FastAPI calls this when a request body is invalid (a missing field, or text
    where a number is expected). It runs INSTEAD of /predict, so this is the place
    to count errors. It still returns the normal 422 response."""
    # TODO (metric 2): add 1 to iris_errors_total here.
    return await request_validation_exception_handler(request, exc)


@app.get("/")
def root():
    return {"message": "IRIS Classifier API"}


@app.post("/predict")
def predict(data: IrisInput):
    request_id = str(uuid.uuid4())

    # One span per request. Attributes on a span can be unique per request
    # (like request_id); labels on a metric must not be, so request_id never
    # goes on a metric.
    with tracer.start_as_current_span("predict") as span:
        span.set_attribute("request_id", request_id)

        # TODO (metric 3): record data.petal_length in iris_petal_length_cm.

        frame = pd.DataFrame([data.model_dump()])[FEATURES]
        species = str(model.predict(frame)[0])   # "setosa", "versicolor" or "virginica"

        # TODO (span): add the predicted species to the span:
        #   span.set_attribute("species", species)

        # Metric 1 (worked example): add 1, labelled with the predicted species.
        predictions_total.add(1, {"species": species})

        return {"request_id": request_id, "species": species}


@app.on_event("shutdown")
def flush_telemetry():
    meter_provider.shutdown()
    tracer_provider.shutdown()

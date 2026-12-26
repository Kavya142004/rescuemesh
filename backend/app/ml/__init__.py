import os

# ONNX Runtime must not send usage data. This has to be set before the import.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

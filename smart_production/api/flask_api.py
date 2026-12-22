# api/flask_api.py
# Optional REST API -- lets external systems POST sensor readings and get predictions.
#
# Run : python api/flask_api.py
# Test:
#   curl -X POST http://localhost:5000/predict \
#     -H "Content-Type: application/json" \
#     -d '{"temperature_c":130,"vibration_mms":1.5,"pressure_bar":5.0,
#          "current_a":13.0,"cycle_time_s":3.5,"output_rate_uph":100}'

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ml"))

from flask import Flask, request, jsonify
from model import predict_live, load_model
from validation import ReadingValidationError, normalize_api_readings

app = Flask(__name__)

@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": "Smart Production Optimization API",
        "endpoints": {
            "POST /predict": "Predict fault from sensor readings",
            "GET  /health":  "Service health check",
        }
    })


@app.route("/health", methods=["GET"])
def health():
    try:
        load_model()
        model_status = "ready"
    except FileNotFoundError:
        model_status = "not_trained -- run: python ml/model.py train"
    return jsonify({"status": "ok", "model": model_status})


@app.route("/predict", methods=["POST"])
def predict():
    try:
        readings = normalize_api_readings(request.get_json(silent=True))
        result = predict_live(readings)
        return jsonify(result)
    except ReadingValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 503
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify({"error": "Prediction failed"}), 500


if __name__ == "__main__":
    print("[flask_api] Running at http://localhost:5000")
    app.run(host="127.0.0.1", port=5000)

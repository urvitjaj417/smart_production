"""Unit and API regression checks for the demo inference path."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))
sys.path.insert(0, str(ROOT / "api"))
from validation import ReadingValidationError, build_features, normalize_api_readings
import model

NOMINAL = {
    "temperature_c": 82, "vibration_mms": 1.5, "pressure_bar": 5.0,
    "current_a": 13.0, "cycle_time_s": 3.5, "output_rate_uph": 100,
}
INVALID = [
    {"temperature_c": "nan"}, {"current_a": True}, {"pressure_bar": None},
    {"temperature_c": 1e308}, {"pressure_bar": -1e-6},
    {"cycle_time_s": 0}, {"cycle_time_s": -1}, {"output_rate_uph": -1},
    {"vibration_mms": -1}, {"current_a": -1},
    {"temperature_c": -274}, {"output_rate_uph": "inf"},
    {"cycle_time_s": 10**1000}, {"temperature_c": "malformed"},
]


def actual_model():
    readings = [
        dict(NOMINAL, temperature_c=60 + i * 3, pressure_bar=4 + i / 10)
        for i in range(30)
    ]
    X = np.array([[build_features(r)[key] for key in model.FEATURE_COLS] for r in readings],
                 dtype=np.float32)
    y = np.array([int(i >= 15) for i in range(30)])
    return Pipeline([
        ("scaler", StandardScaler()),
        ("clf", RandomForestClassifier(n_estimators=10, random_state=42)),
    ]).fit(X, y)


class ValidationTests(unittest.TestCase):
    def test_nominal_and_numeric_string(self):
        self.assertEqual(normalize_api_readings(dict(NOMINAL, pressure_bar="5"))["pressure_bar"], 5)

    def test_missing_and_bad_shapes(self):
        for data in (None, [], {}, "abc", {"temperature_c": 82}):
            with self.subTest(data=data), self.assertRaises(ReadingValidationError):
                normalize_api_readings(data)

    def test_bad_readings(self):
        for overrides in INVALID:
            with self.subTest(overrides=overrides), self.assertRaises(ReadingValidationError):
                normalize_api_readings(dict(NOMINAL, **overrides))

    def test_ratios_are_recomputed(self):
        expected = build_features(NOMINAL)
        self.assertEqual(build_features(dict(NOMINAL, temp_press_ratio=999,
                                              efficiency=999)), expected)

    def test_canonical_names(self):
        canonical = {"temperature": 82, "pressure": 5, "operating_time": 3.5,
                     "output_rate": 100}
        self.assertEqual(build_features(canonical), build_features(NOMINAL))

    def test_inference_with_real_fitted_model(self):
        pipe = actual_model()
        X = np.array([[build_features(NOMINAL)[key] for key in model.FEATURE_COLS]],
                     dtype=np.float32)
        expected = float(pipe.predict_proba(X)[0][1])
        with patch.object(model, "load_model", return_value=pipe):
            result = model.predict_live(NOMINAL)
        self.assertEqual(result["fault_probability"], round(expected, 4))

    def test_invalid_direct_call_before_model_load(self):
        with patch.object(model, "load_model") as loader:
            with self.assertRaises(ReadingValidationError):
                model.predict_live(dict(NOMINAL, pressure_bar=-1))
            loader.assert_not_called()

    def test_post_scaling_overflow(self):
        pipe = actual_model()
        pipe.named_steps["scaler"].scale_[0] = 1e-100
        with patch.object(model, "load_model", return_value=pipe):
            with self.assertRaises(ReadingValidationError):
                model.predict_live(NOMINAL)


class FlaskContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from flask_api import app
        cls.client = app.test_client()
        cls.pipe = actual_model()

    def test_successful_request_with_real_model(self):
        with patch.object(model, "load_model", return_value=self.pipe):
            response = self.client.post("/predict", json=NOMINAL)
        self.assertEqual(response.status_code, 200)
        self.assertIn("fault_probability", response.get_json())

    def test_rejected_inputs_are_400(self):
        for overrides in INVALID:
            with self.subTest(overrides=overrides):
                response = self.client.post("/predict", json=dict(NOMINAL, **overrides))
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

    def test_malformed_and_missing_json(self):
        for payload in ("{", "null", "[]", "{}"):
            response = self.client.post("/predict", data=payload,
                                        content_type="application/json")
            self.assertEqual(response.status_code, 400)

    def test_untrained_model_is_503(self):
        with patch.object(model, "load_model", side_effect=FileNotFoundError("No model")):
            self.assertEqual(self.client.post("/predict", json=NOMINAL).status_code, 503)

    def test_scaled_overflow_is_400(self):
        pipe = actual_model()
        pipe.named_steps["scaler"].scale_[0] = 1e-100
        with patch.object(model, "load_model", return_value=pipe):
            self.assertEqual(self.client.post("/predict", json=NOMINAL).status_code, 400)

if __name__ == "__main__":
    unittest.main()

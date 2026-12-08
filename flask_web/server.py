
from pathlib import Path
import sys
import os
import threading
import atexit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flask import Flask, render_template, request, jsonify
from iot.sensor_source import SerialSensorSource

app = Flask(__name__)

lock = threading.Lock()
source = None
baseline = None
armed = False

# Arduino connection
def close():
    if source is not None:
        source.close()

atexit.register(close)

# Website pages
@app.get('/')
def home():
    return render_template('index.html', page='home')

@app.get('/information')
def information():
    return render_template('index.html', page='information')

@app.get('/measurement')
def measurement():
    return render_template('index.html', page='measurement')

# Start sensor measurement
@app.post('/api/start')
def start():
    global source, baseline, armed

    with lock:
        if source is None or source.snapshot().status.name in (
            'DISCONNECTED', 'UNAVAILABLE', 'DEVICE_ERROR'
        ):
            if source is not None:
                source.close()

            source = SerialSensorSource(
                os.getenv('HYPERPREDICT_SERIAL_PORT', 'COM3')
            )

            if not source.start():
                return jsonify(error=source.snapshot().detail), 503

        snap = source.snapshot()
        baseline = snap.reading.received_at if snap.reading else None
        armed = True

        return jsonify(ok=True)

# Receive heart rate and oxygen readings
@app.get('/api/reading')
def reading():
    global armed

    with lock:
        if not armed or source is None:
            return jsonify(state='idle')

        snap = source.snapshot()

        if snap.status.name in (
            'DEVICE_ERROR', 'DISCONNECTED', 'UNAVAILABLE'
        ):
            armed = False
            return jsonify(state='error', message=snap.detail)

        r = snap.reading

        if (
            r
            and r.received_at != baseline
            and r.finger_detected
            and r.heart_rate_bpm is not None
            and r.spo2_percent is not None
        ):
            armed = False

            return jsonify(
                state='done',
                bpm=r.heart_rate_bpm,
                spo2=r.spo2_percent
            )

        return jsonify(
            state='waiting',
            message=snap.detail
        )

# Machine learning feature schema
@app.get('/api/model-schema')
def model_schema():
    from machine_learning.inference import load_artifacts

    try:
        _, schema = load_artifacts()
        return jsonify(schema)

    except Exception:
        app.logger.exception('Model loading failed')
        return jsonify(error='Model unavailable'), 503

# Machine learning prediction
@app.post('/api/predict')
def predict_hypertension():
    from machine_learning.inference import (
        load_artifacts,
        build_input_row,
        predict
    )

    try:
        model, schema = load_artifacts()
        values = request.get_json(silent=True)

        if not isinstance(values, dict):
            return jsonify(error='Invalid input'), 400

        row, errors = build_input_row(values, schema)

        if errors:
            return jsonify(errors=errors), 400

        return jsonify(predict(model, schema, row))

    except Exception:
        app.logger.exception('Prediction failed')
        return jsonify(error='Prediction unavailable'), 503

# Run Flask website
if __name__ == '__main__':
    app.run(
        host='127.0.0.1',
        port=5000,
        debug=False
    )

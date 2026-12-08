from pathlib import Path
import sys, os, threading, atexit
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flask import Flask, render_template, request, jsonify
from iot.sensor_source import SerialSensorSource
app = Flask(__name__)
lock = threading.Lock()
source = None
baseline = None
armed = False

def close():
    if source is not None: source.close()
atexit.register(close)

@app.get('/')
def home(): return render_template('index.html', page='home')
@app.get('/information')
def information(): return render_template('index.html', page='information')
@app.get('/measurement')
def measurement(): return render_template('index.html', page='measurement')
@app.post('/api/start')
def start():
    global source, baseline, armed
    with lock:
        if source is None or source.snapshot().status.name in ('DISCONNECTED','UNAVAILABLE','DEVICE_ERROR'):
            if source is not None: source.close()
            source = SerialSensorSource(os.getenv('HYPERPREDICT_SERIAL_PORT','COM3'))
            if not source.start(): return jsonify(error=source.snapshot().detail), 503
        snap = source.snapshot()
        baseline = snap.reading.received_at if snap.reading else None
        armed = True
        return jsonify(ok=True)
@app.get('/api/reading')
def reading():
    global armed
    with lock:
        if not armed or source is None: return jsonify(state='idle')
        snap = source.snapshot()
        if snap.status.name in ('DEVICE_ERROR','DISCONNECTED','UNAVAILABLE'):
            armed = False
            return jsonify(state='error',message=snap.detail)
        r = snap.reading
        if r and r.received_at != baseline and r.finger_detected and r.heart_rate_bpm is not None and r.spo2_percent is not None:
            armed = False
            return jsonify(state='done',bpm=r.heart_rate_bpm,spo2=r.spo2_percent)
        return jsonify(state='waiting',message=snap.detail)
if __name__ == '__main__': app.run(host='127.0.0.1',port=5000,debug=False)

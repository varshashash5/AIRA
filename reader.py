import serial, threading, time, datetime, requests
from flask import Flask, jsonify, render_template_string
from collections import deque

app = Flask(__name__)
readings = deque(maxlen=100)
anomaly_flag = {"active": False, "time": None}

SILENCE_THRESHOLD = 500
BREATH_THRESHOLD = 600
APNEA_SECONDS = 4
VULTR_IP = "149.28.124.209"

HTML = """<!DOCTYPE html>
<html><head><title>AIRA</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
</head><body style="font-family:sans-serif;padding:20px;background:#111;color:white">
<h2>AIRA Live Monitor</h2>
<canvas id="chart" width="700" height="200"></canvas>
<p id="status" style="font-size:24px">Monitoring...</p>
<script>
const ctx = document.getElementById('chart').getContext('2d');
const chart = new Chart(ctx, {
  type:'line', data:{labels:[],datasets:[{
    label:'Sound Level', data:[], borderColor:'#3B8BD4',
    tension:0.3, pointRadius:0
  }]}, options:{animation:false,scales:{y:{min:0,max:800}}}
});
setInterval(async () => {
  const d = await fetch('/data').then(r=>r.json());
  chart.data.labels = d.labels;
  chart.data.datasets[0].data = d.values;
  chart.update();
  document.getElementById('status').textContent =
    d.anomaly ? 'APNEA DETECTED' : 'Breathing normal';
  document.getElementById('status').style.color =
    d.anomaly ? 'red' : 'lime';
}, 500);
</script></body></html>"""

@app.route('/')
def index(): return render_template_string(HTML)

@app.route('/data')
def data():
    vals = list(readings)
    return jsonify(labels=list(range(len(vals))),
        values=vals, anomaly=anomaly_flag['active'])

@app.route('/status')
def status(): return jsonify(anomaly_flag)

def read_serial():
    ser = serial.Serial('/dev/tty.usbmodem1301', 9600, timeout=1)
    last_breath = time.time()
    while True:
        try:
            line = ser.readline().decode().strip()
            if line:
                val = int(line)
                readings.append(val)
                if val > BREATH_THRESHOLD:
                    last_breath = time.time()
                    anomaly_flag['active'] = False
                elif time.time() - last_breath > APNEA_SECONDS:
                    anomaly_flag['active'] = True
                    anomaly_flag['time'] = datetime.datetime.now().strftime('%I:%M %p')
                    try:
                        requests.post(f"http://{VULTR_IP}:5000/log",
                            json={"event": "apnea", "time": anomaly_flag['time']},
                            timeout=2)
                    except:
                        pass
        except:
            pass

threading.Thread(target=read_serial, daemon=True).start()
app.run(host='0.0.0.0', port=8080)

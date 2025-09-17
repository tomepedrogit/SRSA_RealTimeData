import socket
import json
from datetime import datetime, timedelta
from collections import defaultdict, deque
from paho.mqtt.client import Client
from influxdb_client import InfluxDBClient, Point, WriteOptions

INFLUX_URL = "https://eu-central-1-1.aws.cloud2.influxdata.com"
INFLUX_TOKEN = "CymtZFb79Juz1ogQ5VojkC7HF2pav9-zqQD-a-LUUL-SC3-twmAdI_xFDr1cT_uMo0dpdJGO2vDns9-jgTW8cA=="
INFLUX_ORG = "srsatesting"
INFLUX_BUCKET = "srsa_bucket_01"

influx = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
write_api = influx.write_api(write_options=WriteOptions(batch_size=1))

GROUP_ID = "grupo01"
MQTT_BROKER = "test.mosquitto.org"
MQTT_PORT = 1883

UDP_IP = "127.0.0.1"
UDP_PORT = 5005

alert_history = defaultdict(lambda: deque(maxlen=10))
ALERTA_JANELA = timedelta(minutes=2)
ALERTA_LIMITE = 3

with open("config/machines.json") as f:
    MACHINES = json.load(f)

mqtt_client = Client()
mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)


sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))


print(f"[INFO] Alert Manager ativo em {UDP_IP}:{UDP_PORT}...")

while True:
    try:
        data, _ = sock.recvfrom(2048)
        payload = json.loads(data.decode())

        machine_id = payload["machine"]
        sensors = payload["sensors"]
        timestamp = payload.get("timestamp", datetime.utcnow().isoformat())

        if machine_id not in MACHINES:
            print(f"[AVISO] Máquina desconhecida: {machine_id}")
            continue

        limits = MACHINES[machine_id]["limits"]

        alert_count = 0
        for param, value in sensors.items():
            if param in limits:
                min_v, max_v = limits[param]
                if value < min_v or value > max_v:
                    alert_count += 1
                    print(f"[ALERTA] {machine_id}: {param}={value} fora de [{min_v}, {max_v}]")

        if alert_count > 0:
            now = datetime.utcnow()
            alert_history[machine_id].append(now)

            recent = [t for t in alert_history[machine_id] if now - t < ALERTA_JANELA]
            if len(recent) >= ALERTA_LIMITE:
                # Enviar alerta MQTT
                alert_topic = f"v3/{GROUP_ID}@ttn/devices/{machine_id}/down/push_alert"
                alert_payload = {
                    "downlinks": [
                        {
                            "f_port": 1,
                            "frm_payload": "QUxFUlRB",  # base64 de "ALERTA"
                            "priority": "NORMAL",
                            "scheduled": timestamp
                        }
                    ]
                }
                status_point = (
                        Point("alerts")
                        .tag("machine", machine_id)
                        .field("status", "CRITICAL")
                        )

                write_api.write(bucket=INFLUX_BUCKET, record=status_point)
                mqtt_client.publish(alert_topic, json.dumps(alert_payload))
                print(f"[ENVIO] ALERTA CRÍTICO enviado para {alert_topic}")

    except Exception as e:
        print(f"[ERRO] Falha ao processar alerta: {e}")
import json
import socket
from datetime import datetime
from paho.mqtt.client import Client
from influxdb_client import InfluxDBClient, Point, WriteOptions

# === CONFIGURAÇÕES ===
GROUP_ID = "grupo01"
MQTT_BROKER = "test.mosquitto.org"
MQTT_PORT = 1883

with open("config/machines.json") as f:
    data = json.load(f)
    MACHINE_IDS = list(data.keys())


# InfluxDB Cloud (substitui pelos teus valores)
# email: srsatesting@gmail.com
# password: srsatest123
INFLUX_URL = "https://eu-central-1-1.aws.cloud2.influxdata.com"
INFLUX_TOKEN = "CymtZFb79Juz1ogQ5VojkC7HF2pav9-zqQD-a-LUUL-SC3-twmAdI_xFDr1cT_uMo0dpdJGO2vDns9-jgTW8cA=="
INFLUX_ORG = "srsatesting"
INFLUX_BUCKET = "srsa_bucket_01"

# UDP
UDP_IP = "127.0.0.1"
UDP_PORT = 5005

# MQTT tópico de entrada (máquina → agente)
def topic_up(machine_id):
    return f"v3/{GROUP_ID}@ttn/devices/{machine_id}/up"

# MQTT tópico de saída (comando para máquina)
def topic_down(machine_id, type_):
    return f"v3/{GROUP_ID}@ttn/devices/{machine_id}/down/push_{type_}"

# === INFLUX CLIENT ===
influx_client = InfluxDBClient(
    url=INFLUX_URL,
    token=INFLUX_TOKEN,
    org=INFLUX_ORG
)
write_api = influx_client.write_api(write_options=WriteOptions(batch_size=1))

# === UDP SOCKET (para Alert Manager) ===
udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# === MQTT CALLBACK ===
def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        decoded = payload['uplink_message']['decoded_payload']
        machine_id = payload['end_device_ids']['machine_id']
        timestamp = payload.get("received_at", datetime.utcnow().isoformat())

        print(f"[RECEBIDO] Dados da máquina {machine_id}: {decoded}")

        # Enviar para o Machine Data Manager (via MQTT interno)
        internal_topic = f"{GROUP_ID}/internal/{machine_id}"
        internal_payload = {
            "group": GROUP_ID,
            "machine": machine_id,
            "timestamp": timestamp,
            "sensors": decoded
        }
        client.publish(internal_topic, json.dumps(internal_payload))

        # Enviar para o Alert Manager (via UDP)
        udp_sock.sendto(json.dumps(internal_payload).encode(), (UDP_IP, UDP_PORT))

        # Guardar no InfluxDB
        point = (
            Point("machine_data")
                .tag("machine", machine_id)
                .field("rpm", float(decoded["rpm"]))
                .field("coolant_temperature", float(decoded["coolant_temperature"]))
                .field("oil_pressure", float(decoded["oil_pressure"]))
                .field("battery_potential", float(decoded["battery_potential"]))
                .field("consumption", float(decoded["consumption"]))
        )
        write_api.write(bucket=INFLUX_BUCKET, record=point)

    except Exception as e:
        print(f"[ERRO] {e}")

# === MQTT SETUP ===
mqttc = Client()
mqttc.on_message = on_message
mqttc.connect(MQTT_BROKER, MQTT_PORT, 60)

# Subscrição aos tópicos das máquinas
for machine in MACHINE_IDS:
    mqttc.subscribe(topic_up(machine))
    print(f"Subscrito a {topic_up(machine)}")

mqttc.loop_forever()

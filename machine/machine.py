import json
import random
import time
import sys
from datetime import datetime
import base64
import paho.mqtt.client as mqtt

# --- Input arguments ---
if len(sys.argv) != 4:
    print("Uso: python3 machine.py <GroupID> <UpdateTime> <MachineCode>")
    sys.exit(1)

GROUP_ID = sys.argv[1]
UPDATE_TIME = int(sys.argv[2])
MACHINE_CODE = sys.argv[3]

MQTT_BROKER = "test.mosquitto.org"
MQTT_PORT = 1883

# --- Load machine ID ---
with open("config/machines.json") as f:
    data = json.load(f)

MACHINE_ID = None
for machine_id, machine_data in data.items():
    if machine_data["code"] == MACHINE_CODE:
        MACHINE_ID = machine_id
        break

if MACHINE_ID is None:
    print(f"[Erro] Código de máquina inválido {MACHINE_CODE}")
    sys.exit(1)

# --- Topics ---
topic_up = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/up"
topic_control = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/down/push_actuator"
topic_alert = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/down/push_alert"

# --- MQTT setup ---
client = mqtt.Client()

# --- Machine state ---
shutdown = False
rpm = random.uniform(1000, 2500)
temperature = random.uniform(80, 95)
oil_pressure = random.uniform(2.0, 6.0)
battery = random.uniform(11.5, 13.5)
consumption = random.uniform(5.0, 25.0)
rssi = random.randint(-90, -70)
snr = round(random.uniform(5.0, 9.0), 1)
channel_rssi = random.randint(-90, -70)
last_alert_time = None  # Grace period before shutdown

# --- Helper functions ---
def clamp(val, min_val, max_val):
    return max(min_val, min(val, max_val))

def update_values():
    global rpm, temperature, oil_pressure, battery, consumption
    global rssi, snr, channel_rssi, shutdown

    if shutdown:
        rpm = max(0, rpm - 200)
        consumption = max(0, consumption - 3)
        oil_pressure = max(0, oil_pressure - 0.3)
        temperature = max(temperature - 1.0, 10.0 if is_celsius() else 50.0)
        if rpm == 0 and oil_pressure == 0 and consumption == 0 and temperature <= (20 if is_celsius() else 68):
            shutdown = False  # Restart
        return

    rpm += random.uniform(-50, 200)
    temperature += random.uniform(-0.5, 1.0)
    oil_pressure += random.uniform(-0.2, 0.4)
    battery += random.uniform(-0.1, 0.2)
    consumption += random.uniform(-1.0, 1.5)

    rssi += random.randint(-3, 3)
    snr += random.uniform(-0.5, 0.5)
    channel_rssi += random.randint(-3, 3)

def is_celsius():
    return data[MACHINE_ID]["units"]["coolant_temperature"] == "°C"

# --- Control message handling ---
def handle_control(payload):
    global rpm, temperature, oil_pressure, battery, consumption
    try:
        raw = payload["downlinks"][0]["frm_payload"]
        decoded = base64.b64decode(raw)
        if len(decoded) < 4:
            return
        _, _, param_id, diff = decoded
        diff = diff if diff < 128 else diff - 256  # signed byte

        if param_id == 0x01: rpm += diff
        elif param_id == 0x02: consumption += diff
        elif param_id == 0x03: temperature += diff
        elif param_id == 0x04: oil_pressure += diff
        elif param_id == 0x05: battery += diff

    except Exception as e:
        print(f"[ERRO] Ao processar comando de controle: {e}")

# --- Alert message handling ---
def handle_alert(payload):
    global shutdown
    try:
        raw = payload["downlinks"][0]["frm_payload"]
        decoded = base64.b64decode(raw).decode()
        if decoded.strip().upper() == "ALERTA":
            print("[ALERTA] 🚨 Shutdown iniciado!")
            shutdown = True
    except Exception as e:
        print(f"[ERRO] Ao processar alerta: {e}")

# --- MQTT callbacks ---
def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        if msg.topic == topic_control:
            handle_control(payload)
        elif msg.topic == topic_alert:
            handle_alert(payload)
    except Exception as e:
        print(f"[ERRO] Falha ao interpretar mensagem MQTT: {e}")

client.on_message = on_message
client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.subscribe(topic_control)
client.subscribe(topic_alert)
client.loop_start()

# --- Generate payload ---
def generate_payload():
    update_values()
    return {
        "end_device_ids": {
            "machine_id": MACHINE_ID,
            "application_id": "srsa_app",
            "dev_eui": "70B3D57ED00347C5",
            "join_eui": "0000000000000000",
            "dev_addr": "260B1234"
        },
        "received_at": datetime.utcnow().isoformat() + "Z",
        "uplink_message": {
            "f_port": 1,
            "f_cnt": random.randint(1000, 9999),
            "frm_payload": "BASE64_ENCODED_PAYLOAD",
            "decoded_payload": {
                "rpm": round(rpm, 2),
                "coolant_temperature": round(temperature, 2),
                "oil_pressure": round(oil_pressure, 2),
                "battery_potential": round(battery, 2),
                "consumption": round(consumption, 2),
                "machine_type": MACHINE_CODE
            },
            "rx_metadata": [{
                "gateway_id": "gateway-1",
                "rssi": clamp(rssi, -120, -50),
                "snr": round(clamp(snr, -20.0, 10.0), 1),
                "channel_rssi": clamp(channel_rssi, -120, -50),
                "uplink_token": "TOKEN"
            }],
            "settings": {
                "data_rate": {
                    "modulation": "LORA",
                    "bandwidth": 125000,
                    "spreading_factor": 7
                },
                "frequency": "868300000",
                "timestamp": int(time.time())
            },
            "consumed_airtime": "0.061696s"
        }
    }

# --- Main loop ---
try:
    while True:
        payload = generate_payload()
        client.publish(topic_up, json.dumps(payload))
        print(f"[{datetime.now()}] Sent data to {topic_up}")
        time.sleep(UPDATE_TIME)

except KeyboardInterrupt:
    print("Simulation stopped.")
    client.loop_stop()
    client.disconnect()

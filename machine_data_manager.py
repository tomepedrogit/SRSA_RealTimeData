import json
import base64
import sys
from paho.mqtt.client import Client

if len(sys.argv) != 2:
    print("Uso: python machine_data_manager.py <GroupID>")
    sys.exit(1)

GROUP_ID = sys.argv[1]
BROKER = "test.mosquitto.org"
PORT = 1883

with open("config/machines.json") as f:
    data = json.load(f)

params_in_bytes = {
    "rpm": 0x01,
    "consumption": 0x02,
    "coolant_temperature": 0x03,
    "oil_pressure": 0x04,
    "battery_potential": 0x05
}

def encode_command(param, diff):
    # Clamp diff to -128 to 127
    diff = max(-128, min(127, diff))
    value = diff & 0xFF  # Convert signed byte to unsigned (two's complement if negative)
    byte_array = bytes([0x01, 0x01, params_in_bytes.get(param, 0x00), value])
    return base64.b64encode(byte_array).decode()

def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        machine_id = payload["machine"]
        sensors = payload["sensors"]

        print(f"[DEBUG] Recebido de {machine_id}: {sensors}")

        if machine_id not in data:
            print(f"[AVISO] Máquina desconhecida: {machine_id}")
            return

        limites = data[machine_id]["limits"]

        for param, value in sensors.items():
            if param not in limites:
                continue

            try:
                value = float(value)
            except ValueError:
                print(f"[ERRO] Valor inválido para {param}: {value}")
                continue

            min_v, max_v = limites[param]

            if value > max_v:
                diff = int(max_v - value)
            elif value < min_v:
                diff = int(min_v - value)
            else:
                continue  # Value is in range

            # Enforce minimum correction size
            if 0 < abs(diff) < 5:
                diff = -5 if diff < 0 else 5

            # Clamp to signed byte range
            diff = max(-128, min(127, diff))

            encoded = encode_command(param, diff)
            down_topic = f"v3/{GROUP_ID}@ttn/devices/{machine_id}/down/push_actuator"
            down_msg = {
                "downlinks": [
                    {
                        "frm_payload": encoded,
                        "f_port": 10,
                        "priority": "NORMAL"
                    }
                ]
            }
            client.publish(down_topic, json.dumps(down_msg))
            print(f"[COMANDO] {machine_id}: {param}={value} fora dos limites → ajuste {diff}")

    except Exception as e:
        print(f"[ERRO] {e}")

# === MQTT setup
mqttc = Client()
mqttc.on_message = on_message
mqttc.connect(BROKER, PORT, 60)

for machine_id in data:
    topic = f"{GROUP_ID}/internal/{machine_id}"
    mqttc.subscribe(topic)
    print(f"[MQTT] Subscrito a {topic}")

mqttc.loop_forever()

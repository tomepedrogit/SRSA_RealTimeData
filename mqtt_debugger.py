import paho.mqtt.client as mqtt
from datetime import datetime
import json

BROKER = "test.mosquitto.org"  # 10.6.1.9
PORT = 1883
GROUP_ID = "grupo01"


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
    except:
        payload = msg.payload.decode()
    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Tópico: {msg.topic}")
    print("Mensagem:", json.dumps(payload, indent=2))

client = mqtt.Client()
client.on_message = on_message
client.connect(BROKER, PORT, 60)

wildcard_topic = f"v3/{GROUP_ID}@ttn/#"
client.subscribe(wildcard_topic)
print(f"[INFO] Subscrito a '{wildcard_topic}' e à escuta...")
client.loop_forever()
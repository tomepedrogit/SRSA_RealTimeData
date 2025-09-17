import json
import sys
from utils.mqtt_client import MQTTClient  # Garante que mqtt_client.py está em utils/

# ====================
# Configurações
# ====================
if len(sys.argv) != 3:
    print("Uso: python receiver.py <GroupID> <MachineID>")
    sys.exit(1)

GROUP_ID = sys.argv[1]
MACHINE_ID = sys.argv[2]
BROKER = "test.mosquitto.org"
PORT = 1883

# Tópicos que o receiver deve escutar
topic_control = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/down/push_actuator"
topic_alert = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/down/push_alert"

# ====================
# Função de Callback
# ====================
def handle_message(client, userdata, msg):
    print(f"[RECEBIDO] Tópico: {msg.topic}")
    try:
        data = json.loads(msg.payload.decode())
        downlink = data.get("downlinks", [])[0]

        payload = downlink.get("frm_payload", "")
        scheduled = downlink.get("scheduled", "N/A")

        print(f"[INFO] Payload recebido: {payload}")
        print(f"[INFO] Agendado para: {scheduled}")

        # Aqui podes simular ações, por exemplo:
        if payload == "ALERTA":
            print("[AÇÃO] ⚠️ Ativar sirene ou LED de alerta!")
        elif payload == "LIGAR":
            print("[AÇÃO] 🔧 Ligar atuador.")
        elif payload == "DESLIGAR":
            print("[AÇÃO] 📴 Desligar atuador.")
        else:
            print("[AÇÃO] ❓ Comando desconhecido.")

    except Exception as e:
        print(f"[ERRO] Erro ao processar a mensagem: {e}")

# ====================
# Execução principal
# ====================
if __name__ == "__main__":
    mqttc = MQTTClient(BROKER, PORT, on_message=handle_message)
    mqttc.subscribe(topic_control)
    mqttc.subscribe(topic_alert)
    mqttc.start()

    try:
        input("🟢 Receiver ativo. Pressiona Enter para sair...\n")
    except KeyboardInterrupt:
        pass
    finally:
        mqttc.stop()

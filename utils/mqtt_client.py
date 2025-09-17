import paho.mqtt.client as mqtt

class MQTTClient:
    def __init__(self, broker, port, on_message=None):
        self.client = mqtt.Client()
        if on_message:
            self.client.on_message = on_message
        self.client.connect(broker, port, 60)

    def subscribe(self, topic):
        self.client.subscribe(topic)
        print(f"Subscribed to {topic}")

    def publish(self, topic, payload):
        self.client.publish(topic, payload)

    def start(self):
        self.client.loop_start()

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

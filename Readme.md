Dependencies:
json
time
sys
datetime
random
socket
base64
threading
re
subprocess
collections
paho.mqtt.client
influxdb_client

How-to:
Run all non machine.py files and then use run_all_machines.py to start gathering sensor data, connect to Grafana and check out the dashboard, eventually the values wander outside the intended range and alerts will start lowering the results while the machine tries to up them simultaneously.
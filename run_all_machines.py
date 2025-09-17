import json
import subprocess

GROUP_ID = "grupo01"
UPDATE_INTERVAL = "5"
CONFIG_PATH = "config/machines.json"

# Load machine codes from the config
with open(CONFIG_PATH) as f:
    machines = json.load(f)

for machine_id, info in machines.items():
    machine_code = info["code"]
    print(f"Starting simulation for {machine_id} ({machine_code})...")

    subprocess.Popen([
        "python", "machine/machine.py",
        GROUP_ID,
        UPDATE_INTERVAL,
        machine_code
    ])

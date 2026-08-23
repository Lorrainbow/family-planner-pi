import json
import threading
from typing import Callable

import paho.mqtt.client as mqtt


class ZigbeeHandler:
    def __init__(self, mqtt_config: dict, task_callback: Callable[[str, dict], None]):
        self.broker = mqtt_config.get('broker', 'localhost')
        self.port = mqtt_config.get('port', 1883)
        self.username = mqtt_config.get('username')
        self.password = mqtt_config.get('password')
        self.topic_prefix = mqtt_config.get('topic_prefix', 'zigbee2mqtt').rstrip('/')
        self.client_id = mqtt_config.get('client_id')
        self.task_callback = task_callback

        self.client = mqtt.Client(client_id=self.client_id)
        if self.username and self.password:
            self.client.username_pw_set(self.username, self.password)

        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def start(self):
        def run():
            try:
                self.client.connect(self.broker, self.port, keepalive=60)
                self.client.loop_forever()
            except Exception as exc:
                print('Failed to connect to MQTT broker:', exc)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print(f'Connected to MQTT broker at {self.broker}:{self.port}')
            client.subscribe(f'{self.topic_prefix}/#')
        else:
            print('MQTT connection failed with rc=', rc)

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode('utf-8'))
        except json.JSONDecodeError:
            print('Received non-JSON MQTT payload on', msg.topic)
            return

        prefix = f'{self.topic_prefix}/'
        if not msg.topic.startswith(prefix):
            return

        device_name = msg.topic[len(prefix):]
        if device_name.startswith('bridge/'):
            return
        self.process_message(device_name, payload)

    def process_message(self, device_name: str, payload: dict):
        print(f'Received Zigbee MQTT message from {device_name}: {payload}')
        if self.task_callback:
            self.task_callback(device_name, payload)
import time
import json
import dht
from machine import Pin, ADC
from umqtt.simple import MQTTClient


BED_ID = "bed1"
WIFI_SSID = "Wokwi-GUEST"
WIFI_PASSWORD = ""
MQTT_HOST = "broker.hivemq.com"
MQTT_PORT = 1883
PUBLISH_INTERVAL_MS = 2000
DEBOUNCE_MS = 50

ROOT_TOPIC = "cs412/team_pm/"
VITALS_TOPIC = ROOT_TOPIC + BED_ID + "/vitals"
STATUS_TOPIC = ROOT_TOPIC + BED_ID + "/status"
CLIENT_ID = "cs412-" + BED_ID

adc = ADC(Pin(34))
adc.atten(ADC.ATTN_11DB)
temperature_sensor = dht.DHT22(Pin(15))
call_button = Pin(4, Pin.IN, Pin.PULL_UP)


def connect_wifi():
    import network

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        deadline = time.ticks_add(time.ticks_ms(), 15000)
        while not wlan.isconnected() and time.ticks_diff(deadline, time.ticks_ms()) > 0:
            time.sleep_ms(250)
    if not wlan.isconnected():
        raise OSError("Wi-Fi connection timed out")
    print("Wi-Fi connected:", wlan.ifconfig()[0])


def read_heart_rate():
    raw = adc.read_u16()
    return 40 + (raw * 120 // 65535)


def read_temperature():
    try:
        temperature_sensor.measure()
        value = temperature_sensor.temperature()
        if value is None:
            return None
        value = float(value)
        if value != value or value < 30 or value > 45:
            return None
        return round(value, 1)
    except (OSError, ValueError) as error:
        print("DHT22 read failed:", error)
        return None


def read_call_button(state):
    now = time.ticks_ms()
    raw_pressed = call_button.value() == 0
    if raw_pressed != state["candidate"]:
        state["candidate"] = raw_pressed
        state["changed_at"] = now
    elif (
        raw_pressed != state["stable"]
        and time.ticks_diff(now, state["changed_at"]) >= DEBOUNCE_MS
    ):
        state["stable"] = raw_pressed
    return 1 if state["stable"] else 0


def make_client():
    client = MQTTClient(CLIENT_ID, MQTT_HOST, port=MQTT_PORT, keepalive=30)
    client.set_last_will(STATUS_TOPIC, b'{"online":false}', retain=True, qos=1)
    client.connect()
    client.publish(STATUS_TOPIC, b'{"online":true}', retain=True, qos=1)
    print("MQTT connected as", CLIENT_ID)
    return client


def run():
    button_state = {
        "candidate": call_button.value() == 0,
        "stable": call_button.value() == 0,
        "changed_at": time.ticks_ms(),
    }

    while True:
        try:
            connect_wifi()
            client = make_client()
            next_publish = time.ticks_ms()
            while True:
                now = time.ticks_ms()
                call_value = read_call_button(button_state)
                if time.ticks_diff(now, next_publish) >= 0:
                    payload = {
                        "hr": read_heart_rate(),
                        "temp": read_temperature(),
                        "call": call_value,
                    }
                    client.publish(VITALS_TOPIC, json.dumps(payload))
                    print("Published:", payload)
                    next_publish = time.ticks_add(now, PUBLISH_INTERVAL_MS)
                time.sleep_ms(50)
        except OSError as error:
            print("Network/MQTT error; reconnecting:", error)
            time.sleep(2)


run()

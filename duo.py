import time
import board
import pwmio
import ipaddress
import wifi
import socketpool
import os
import ssl
import gc 
import adafruit_json_stream
import adafruit_requests #as requests
from adafruit_motor import servo
import adafruit_connection_manager #import get_radio_socketpool


#servo set up 
gpioPin = board.GP22
pwm = pwmio.PWMOut(gpioPin, duty_cycle=0, frequency=50)
# via docs, the servo is 270 degrees positional with a Pulse Width Range: 500-2500μsec
my_servo = servo.Servo(pwm, min_pulse=500, max_pulse=2500, actuation_range=270)
my_servo.angle = 0

#switch
switch = digitalio.DigitalInOut(board.GP15)
switch.direction = digitalio.Direction.INPUT
switch.pull = digitalio.Pull.UP  # or Pull.DOWN depending on your wiring
last_switch_state = switch.value  # track last state

#save states
face_angles = [0, 90, 180, 270]
current_face = 0


# Get WiFi details, ensure these are setup in settings.toml
ssid = os.getenv("CIRCUITPY_WIFI_SSID")
password = os.getenv("CIRCUITPY_WIFI_PASSWORD")

if None in [ssid, password]:
    raise RuntimeError(
        "Missing ssid and password in settings.toml"
    )

print()
print("Connecting to WiFi")

#  connect
try:
    wifi.radio.connect(ssid, password)
except TypeError:
    print("Could not find WiFi info. Check your settings.toml file!")
    raise

print("Connected to WiFi")

# Create socket pool + requests session
pool = adafruit_connection_manager.get_radio_socketpool(wifi.radio)
ssl_context = ssl.create_default_context()
#duolingo's root certificate 
ssl_cert = '''-----BEGIN CERTIFICATE-----
MIIDxTCCAq2gAwIBAgIBADANBgkqhkiG9w0BAQsFADCBgzELMAkGA1UEBhMCVVMx
EDAOBgNVBAgTB0FyaXpvbmExEzARBgNVBAcTClNjb3R0c2RhbGUxGjAYBgNVBAoT
EUdvRGFkZHkuY29tLCBJbmMuMTEwLwYDVQQDEyhHbyBEYWRkeSBSb290IENlcnRp
ZmljYXRlIEF1dGhvcml0eSAtIEcyMB4XDTA5MDkwMTAwMDAwMFoXDTM3MTIzMTIz
NTk1OVowgYMxCzAJBgNVBAYTAlVTMRAwDgYDVQQIEwdBcml6b25hMRMwEQYDVQQH
EwpTY290dHNkYWxlMRowGAYDVQQKExFHb0RhZGR5LmNvbSwgSW5jLjExMC8GA1UE
AxMoR28gRGFkZHkgUm9vdCBDZXJ0aWZpY2F0ZSBBdXRob3JpdHkgLSBHMjCCASIw
DQYJKoZIhvcNAQEBBQADggEPADCCAQoCggEBAL9xYgjx+lk09xvJGKP3gElY6SKD
E6bFIEMBO4Tx5oVJnyfq9oQbTqC023CYxzIBsQU+B07u9PpPL1kwIuerGVZr4oAH
/PMWdYA5UXvl+TW2dE6pjYIT5LY/qQOD+qK+ihVqf94Lw7YZFAXK6sOoBJQ7Rnwy
DfMAZiLIjWltNowRGLfTshxgtDj6AozO091GB94KPutdfMh8+7ArU6SSYmlRJQVh
GkSBjCypQ5Yj36w6gZoOKcUcqeldHraenjAKOc7xiID7S13MMuyFYkMlNAJWJwGR
tDtwKj9useiciAF9n9T521NtYJ2/LOdYq7hfRvzOxBsDPAnrSTFcaUaz4EcCAwEA
AaNCMEAwDwYDVR0TAQH/BAUwAwEB/zAOBgNVHQ8BAf8EBAMCAQYwHQYDVR0OBBYE
FDqahQcQZyi27/a9BUFuIMGU2g/eMA0GCSqGSIb3DQEBCwUAA4IBAQCZ21151fmX
WWcDYfF+OwYxdS2hII5PZYe096acvNjpL9DbWu7PdIxztDhC2gV7+AJ1uP2lsdeu
9tfeE8tTEH6KRtGX+rcuKxGrkLAngPnon1rpN5+r5N9ss4UXnT3ZJE95kTXWXwTr
gIOrmgIttRD02JDHBHNA7XIloKmf7J6raBKZV8aPEjoJpL1E/QYVN8Gb5DKj7Tjo
2GTzLH4U/ALqn83/B2gX2yKQOC16jdFU8WnjXzPKej17CuPKf1855eJ1usV2GDPO
LPAvTK33sefOT6jEm0pUBsV/fdUID+Ic/n4XuKxe9tQWskMJDE32p2u0mYRlynqI
4uJEvlz36hz1
-----END CERTIFICATE-----
'''
ssl_context.load_verify_locations(cadata=ssl_cert)

requests = adafruit_requests.Session(pool, ssl_context)

jwt_token = ""
username = ""

headers = {
    "Authorization": f"Bearer {jwt_token}",
    "User-Agent": "Mozilla/5.0"
}

def callEndpoint():
    # Make GET request
    url = f"https://www.duolingo.com/users/{username}"
    doneLesson = None
    daysSinceLastLesson = None

    with requests.get(url, headers=headers) as response:
            json_data = adafruit_json_stream.load(response.iter_content(chunk_size=128))
            
            for key in json_data:
                
                #last streak dict -> look for days_ago
                if "streak_extended_today" == key:
                    doneLesson = json_data["streak_extended_today"]
                elif "last_streak" == key:
                    daysSinceLastLesson = json_data["last_streak"]["days_ago"]
                    
                if doneLesson is not None and daysSinceLastLesson is not None:
                    response.close() #close socket
                    gc.collect()
                    break
                
                gc.collect() 
                    
           
    print(doneLesson)
    print(daysSinceLastLesson)
    return doneLesson, daysSinceLastLesson

def switchFace(current):
    new_angle = current + 90
    if new_angle > 270:
        new_angle = 0


while True:
    # if button is pressed
    
    # else check the api
    doneLesson, days = callEndpoint()
    
    # happy face -> lesson is done -> days ago is 0 and streak extended is true
    if doneLesson and days == 0:
        my_servo.angle = 0

    elif not doneLesson and days == 1:
        now = time.localtime()
        seconds_today = now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec
        end_of_day = 24 * 3600
        hrsUntilMid = (end_of_day - seconds_today) / 3600.0
        
        
        # droppy face -> false and 2 hours before midnight -> days ago is 1 and streak extended is false 
        if hrsUntilMid <= 2:
            my_servo.angle = 180
        # side eye face -> false and 8 hours before midnight -> days ago is 1 and streak extended is false
        if hrsUntilMid <= 8:
            my_servo.angle = 90
            
            
    # sad face -> false and midnight/past midnight/ freeze streak used or havent been on grind -> days ago is > 1 and steak extended is false
    elif days > 1:
        my_servo.angle = 270



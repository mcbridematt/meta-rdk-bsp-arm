#!/bin/sh
set -e
apk add python3 \
    mosquitto \
    protoc \
    git
mv /etc/mosquitto/mosquitto.conf /etc/mosquitto/mosquitto.conf.example
cat <<'EOF' > /etc/mosquitto/mosquitto.conf
listener 1883
allow_anonymous true
EOF
mkdir /opt/usp
python3 -m venv /opt/usp
cd /opt/usp
. ./bin/activate
git clone https://github.com/rdkcentral/rdkb-usp-reference-controller.git
cd rdkb-usp-reference-controller
sed -i 's/10.2.175.86/127.0.0.1/g' app.py
head -n 5 requirements.txt > requirements.min.txt
echo 'protobuf>=6.33.5,<7' >> requirements.min.txt
echo 'paho-mqtt>=2.0,<3' >> requirements.min.txt

pip install -r requirements.min.txt
protoc --python_out=. usp-msg-1-2.proto usp-record-1-2.proto

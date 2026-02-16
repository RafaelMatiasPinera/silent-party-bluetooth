#!/bin/bash

# Paquetes del sistema
sudo apt update
sudo apt install -y bluez bluez-tools pulseaudio pulseaudio-module-bluetooth
sudo apt install -y python3 python3-pip python3-venv libbluetooth-dev portaudio19-dev

# Entorno virtual y dependencias Python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Generar beeps
python generate_beep.py

echo "✅ Instalación completa!"

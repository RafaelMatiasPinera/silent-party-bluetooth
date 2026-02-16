# 🎧 Audio Sync Dashboard

Sistema de sincronización de audio multi-dispositivo Bluetooth con dashboard web. Reproduce audio simultáneamente en múltiples auriculares Bluetooth compensando automáticamente las diferencias de latencia.

![Python](https://img.shields.io/badge/Python-3.8+-blue)
![Platform](https://img.shields.io/badge/Platform-Linux-orange)
![License](https://img.shields.io/badge/License-MIT-green)

## ✨ Características

- 🎯 **Sincronización precisa** - Compensa latencias entre dispositivos
- 🔊 **Virtual Sink** - Todo el audio del sistema en todos los auriculares
- 🤖 **Calibración automática** - Por correlación acústica
- 📡 **Múltiples adaptadores BT** - Soporte para varios dongles USB
- 🔈 **Volumen individual** - Control independiente por dispositivo
- 🔄 **Auto-recalibración** - Ajuste cada 60 segundos
- 🌐 **Dashboard web** - Interfaz completa de gestión

## 📁 Estructura del Proyecto
```
audio-sync/
├── README.md                 # Documentación
├── LICENSE                   # Licencia MIT
├── .gitignore               # Archivos ignorados por git
├── requirements.txt         # Dependencias Python
├── dashboard_server.py      # Servidor principal
├── generate_beep.py         # Generador de beeps de calibración
├── templates/
│   └── dashboard.html       # Interfaz web
└── screenshots/             # (opcional) Capturas de pantalla
```

## 🎯 Casos de Uso

- Silent discos / fiestas silenciosas
- Eventos con audio compartido
- Guías turísticas
- Clases de fitness
- Gaming en grupo

## 📥 Instalación

### Requisitos del sistema
```bash
# Ubuntu/Debian/Mint
sudo apt update
sudo apt install -y bluez bluez-tools pulseaudio pulseaudio-module-bluetooth
sudo apt install -y python3 python3-pip python3-venv libbluetooth-dev portaudio19-dev
```

### Clonar e instalar
```bash
# Clonar repositorio
git clone https://github.com/TU_USUARIO/audio-sync.git
cd audio-sync

# Crear entorno virtual
python3 -m venv venv
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt

# Generar beeps de calibración
python generate_beep.py
```

## 🚀 Uso
```bash
# Activar entorno virtual
source venv/bin/activate

# Iniciar dashboard
python dashboard_server.py
```

Abrí tu navegador en: **http://localhost:5000**

### Pasos:

1. **📡 Conexiones** → Conecta tus auriculares BT
2. **🎯 Calibración** → Calibra latencias (manual o automática)
3. **🔊 Virtual Sink** → Activa la sincronización
4. **🔈 Volumen** → Ajusta volúmenes individuales (opcional)
5. **¡Reproduce!** → Spotify, YouTube, lo que quieras

## 🛠️ Hardware Recomendado

### Para 2-6 auriculares (~$50)
- PC/Laptop con Linux
- 2-3× TP-Link UB400 Bluetooth ($10 c/u)
- Hub USB 3.0 pasivo ($12)

### Para 7-15 auriculares (~$100)
- PC con Linux (i3+)
- 5-8× TP-Link UB400/UB500 ($10-13 c/u)
- Hub USB 3.0 activo con fuente ($25)

**Regla:** ~2 auriculares por adaptador BT

## 🔧 Troubleshooting

### Adaptadores no aparecen
```bash
hciconfig
sudo hciconfig hci0 up
```

### No se escucha audio
```bash
pactl list sinks short | grep sync_output
pactl set-default-sink sync_output
```

### Error scipy/numpy
```bash
pip install scipy numpy
```

## 📊 Cómo funciona
```
Audio Source (Spotify/YouTube)
    ↓
Virtual Sink (sync_output)
    ↓
┌────┬────┬────┐
│ BT │ BT │ BT │ ← Delays compensatorios
└─┬──┴─┬──┴─┬──┘
  🎧   🎧   🎧   ← Todos sincronizados
```

1. Captura audio del sistema
2. Calcula latencia máxima
3. Añade delays a dispositivos rápidos
4. Todos escuchan sincronizados

## 🤝 Contribuir

Pull requests bienvenidos. Para cambios grandes, abre un issue primero.

## 📜 Licencia

MIT License - ver [LICENSE](LICENSE)

## 🙏 Créditos

Basado en BlueZ, PulseAudio y Flask.

---

**⭐ Si te sirvió, dejá una estrella!**

from flask import Flask, render_template, jsonify, request
import subprocess
import json
import time
import threading
from pathlib import Path
import numpy as np
import wave

app = Flask(__name__)

LATENCY_DB = Path('latencies.json')

class UnifiedAudioManager:
    def __init__(self):
        self.virtual_sink_active = False
        self.virtual_sink_name = "sync_output"
        self.auto_recalibrate = False
        self.recalibrate_thread = None
        self.load_latencies()
    
    # ==================== LATENCIAS ====================
    
    def load_latencies(self):
        """Carga latencias guardadas"""
        if LATENCY_DB.exists():
            with open(LATENCY_DB, 'r') as f:
                return json.load(f)
        return {}
    
    def save_latencies(self, latencies):
        """Guarda latencias"""
        with open(LATENCY_DB, 'w') as f:
            json.dump(latencies, f, indent=2)
    
    # ==================== BLUETOOTH ====================
    
    def get_controllers(self):
        """Lista adaptadores BT"""
        result = subprocess.run(['hciconfig'], capture_output=True, text=True)
        
        controllers = []
        current = None
        
        for line in result.stdout.split('\n'):
            if line.startswith('hci'):
                name = line.split(':')[0].strip()
                current = {'name': name, 'mac': None, 'status': 'DOWN'}
                controllers.append(current)
            
            if current and 'BD Address:' in line:
                current['mac'] = line.split('BD Address:')[1].split()[0].strip()
            
            if current and 'UP RUNNING' in line:
                current['status'] = 'UP'
        
        return controllers
    
    def get_bluetooth_devices(self):
        """Obtiene dispositivos BT desde PulseAudio y bluetoothctl"""
        result = subprocess.run(['pactl', 'list', 'sinks', 'short'], 
                              capture_output=True, text=True)
        
        devices = []
        
        # Dispositivos conectados (desde PulseAudio)
        for line in result.stdout.split('\n'):
            if 'bluez' in line:
                parts = line.split('\t')
                if len(parts) >= 2:
                    sink_name = parts[1]
                    sink_id = parts[0]
                    mac = sink_name.split('.')[1].replace('_', ':')
                    name = self.get_device_name(mac)
                    controller = self.detect_controller(mac)
                    
                    latencies = self.load_latencies()
                    latency = latencies.get(mac, {}).get('latency_ms', None)
                    
                    # Obtener volumen
                    volume = self.get_sink_volume(sink_name)
                    
                    devices.append({
                        'mac': mac,
                        'name': name,
                        'connected': True,
                        'controller': controller,
                        'sink_name': sink_name,
                        'sink_id': sink_id,
                        'latency_ms': latency,
                        'calibrated': mac in latencies,
                        'volume': volume
                    })
        
        # Dispositivos emparejados pero no conectados
        paired_result = subprocess.run(['bluetoothctl', 'devices'], 
                                      capture_output=True, text=True)
        
        connected_macs = [d['mac'] for d in devices]
        
        for line in paired_result.stdout.split('\n'):
            if line.startswith('Device'):
                parts = line.split(maxsplit=2)
                if len(parts) >= 3:
                    mac = parts[1]
                    if mac not in connected_macs:
                        name = parts[2]
                        latencies = self.load_latencies()
                        latency = latencies.get(mac, {}).get('latency_ms', None)
                        
                        devices.append({
                            'mac': mac,
                            'name': name,
                            'connected': False,
                            'controller': None,
                            'sink_name': None,
                            'sink_id': None,
                            'latency_ms': latency,
                            'calibrated': mac in latencies,
                            'volume': 100
                        })
        
        return devices
    
    def get_device_name(self, mac):
        """Obtiene nombre del dispositivo"""
        result = subprocess.run(['bluetoothctl', 'info', mac], 
                              capture_output=True, text=True)
        
        for line in result.stdout.split('\n'):
            if 'Name:' in line:
                return line.split('Name:')[1].strip()
        
        return f"Device {mac}"
    
    def detect_controller(self, device_mac):
        """Detecta adaptador del dispositivo"""
        controllers = self.get_controllers()
        
        for ctrl in controllers:
            cmd = f"hcitool -i {ctrl['name']} con"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if device_mac.upper() in result.stdout.upper():
                return ctrl['name']
        
        return 'Unknown'
    
    def connect_device(self, device_mac, controller='hci0'):
        """Conecta dispositivo a adaptador específico"""
        controllers = self.get_controllers()
        controller_mac = None
        
        for ctrl in controllers:
            if ctrl['name'] == controller:
                controller_mac = ctrl['mac']
                break
        
        if not controller_mac:
            return False
        
        # Desconectar
        subprocess.run(['bluetoothctl', 'disconnect', device_mac], 
                      capture_output=True)
        time.sleep(1)
        
        # Conectar al adaptador específico
        commands = f"""bluetoothctl << EOF
select {controller_mac}
connect {device_mac}
exit
EOF"""
        
        subprocess.run(commands, shell=True, capture_output=True)
        time.sleep(2)
        
        return True
    
    def disconnect_device(self, device_mac):
        """Desconecta dispositivo"""
        result = subprocess.run(['bluetoothctl', 'disconnect', device_mac], 
                              capture_output=True)
        time.sleep(1)
        return result.returncode == 0
    
    # ==================== VOLUMEN ====================
    
    def get_sink_volume(self, sink_name):
        """Obtiene volumen de un sink (0-100)"""
        result = subprocess.run(['pactl', 'list', 'sinks'], 
                              capture_output=True, text=True)
        
        lines = result.stdout.split('\n')
        in_sink = False
        
        for i, line in enumerate(lines):
            if f'Name: {sink_name}' in line:
                in_sink = True
            
            if in_sink and 'Volume:' in line:
                # Formato: Volume: front-left: 65536 / 100% / 0.00 dB
                try:
                    percent = line.split('/')[1].strip().replace('%', '')
                    return int(percent)
                except:
                    return 100
        
        return 100
    
    def set_sink_volume(self, sink_name, volume):
        """Establece volumen de un sink (0-100)"""
        volume = max(0, min(100, volume))  # Clamp 0-100
        
        cmd = f"pactl set-sink-volume {sink_name} {volume}%"
        result = subprocess.run(cmd, shell=True, capture_output=True)
        
        return result.returncode == 0
    
    # ==================== CALIBRACIÓN ====================
    
    def play_calibration_beep(self, mac):
        """Reproduce beep de calibración"""
        devices = self.get_bluetooth_devices()
        device = next((d for d in devices if d['mac'] == mac), None)
        
        if not device or not device['connected']:
            return None
        
        start_time = time.time() * 1000
        
        beep_file = "beep.wav"
        cmd = f"paplay --device={device['sink_name']} {beep_file}"
        subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        return start_time
    
    def save_calibration(self, mac, latency_ms):
        """Guarda latencia calibrada"""
        latencies = self.load_latencies()
        
        if mac not in latencies:
            latencies[mac] = {}
        
        latencies[mac]['latency_ms'] = latency_ms
        latencies[mac]['name'] = self.get_device_name(mac)
        
        self.save_latencies(latencies)
        return True
    
    # ==================== CALIBRACIÓN AUTOMÁTICA ====================
    
    def auto_calibrate_acoustic(self, mac):
        """Calibración automática por correlación acústica"""
        devices = self.get_bluetooth_devices()
        device = next((d for d in devices if d['mac'] == mac), None)
        
        if not device or not device['connected']:
            return {'success': False, 'error': 'Device not connected'}
        
        try:
            # Generar beep único
            beep = self.generate_unique_beep()
            beep_file = '/tmp/auto_calibrate_beep.wav'
            self.save_beep(beep, beep_file)
            
            # Iniciar grabación
            recording_file = '/tmp/calibration_recording.wav'
            
            # Grabar por 3 segundos con micrófono default
            rec_process = subprocess.Popen(
                f"arecord -f S16_LE -r 44100 -d 3 {recording_file}",
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            
            # Esperar 0.5s para que grabación esté estable
            time.sleep(0.5)
            
            # Reproducir beep en auriculares
            start_time = time.time()
            subprocess.run(
                f"paplay --device={device['sink_name']} {beep_file}",
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            
            # Esperar a que termine la grabación
            rec_process.wait()
            
            # Analizar grabación
            latency = self.analyze_recording(beep, recording_file)
            
            if latency:
                self.save_calibration(mac, latency)
                return {
                    'success': True,
                    'latency_ms': latency,
                    'method': 'acoustic'
                }
            else:
                return {
                    'success': False,
                    'error': 'Could not detect beep in recording'
                }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def generate_unique_beep(self):
        """Genera beep con frecuencia única para detección"""
        sample_rate = 44100
        duration = 0.15
        frequency = 2000  # 2kHz - frecuencia distintiva
        
        t = np.linspace(0, duration, int(sample_rate * duration))
        beep = np.sin(2 * np.pi * frequency * t)
        
        # Envelope
        fade = int(sample_rate * 0.01)
        beep[:fade] *= np.linspace(0, 1, fade)
        beep[-fade:] *= np.linspace(1, 0, fade)
        
        return beep
    
    def save_beep(self, beep, filename):
        """Guarda beep como WAV"""
        with wave.open(filename, 'w') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(44100)
            wav.writeframes((beep * 32767).astype(np.int16).tobytes())
    
    def analyze_recording(self, reference_beep, recording_file):
        """Analiza grabación para detectar latencia"""
        try:
            # Leer grabación
            with wave.open(recording_file, 'r') as wav:
                recording = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16)
            
            # Normalizar
            recording = recording.astype(float) / 32768.0
            reference_beep = reference_beep / np.max(np.abs(reference_beep))
            
            # Cross-correlation
            from scipy import signal
            correlation = signal.correlate(recording, reference_beep, mode='valid')
            
            # Encontrar pico máximo
            peak_idx = np.argmax(np.abs(correlation))
            
            # Calcular latencia
            sample_rate = 44100
            latency_samples = peak_idx
            latency_ms = int((latency_samples / sample_rate) * 1000)
            
            # Validar que sea razonable (50-500ms)
            if 50 <= latency_ms <= 500:
                return latency_ms
            else:
                return None
        
        except Exception as e:
            print(f"Error analyzing: {e}")
            return None
    
    # ==================== VIRTUAL SINK ====================
    
    def is_virtual_sink_active(self):
        """Verifica si el virtual sink está activo"""
        result = subprocess.run(['pactl', 'list', 'sinks', 'short'], 
                              capture_output=True, text=True)
        
        return self.virtual_sink_name in result.stdout
    
    def create_virtual_sink(self):
        """Crea virtual sink y loopbacks"""
        print("🔊 Creando virtual sink...")
        
        # Limpiar configuración anterior
        self.destroy_virtual_sink()
        
        # Crear null sink
        cmd = f"pactl load-module module-null-sink sink_name={self.virtual_sink_name} sink_properties=device.description='Audio_Sincronizado'"
        result = subprocess.run(cmd, shell=True, capture_output=True)
        
        if result.returncode != 0:
            return False
        
        # Obtener dispositivos BT conectados
        devices = self.get_bluetooth_devices()
        connected = [d for d in devices if d['connected']]
        
        if not connected:
            return False
        
        # Calcular latencia máxima
        latencies = [d['latency_ms'] or 0 for d in connected]
        max_latency = max(latencies) if latencies else 0
        
        print(f"📡 Creando loopbacks (max latency: {max_latency}ms)")
        
        # Crear loopbacks
        for device in connected:
            delay_ms = max_latency - (device['latency_ms'] or 0)
            
            cmd = f"""pactl load-module module-loopback \
                source={self.virtual_sink_name}.monitor \
                sink={device['sink_name']} \
                latency_msec={delay_ms} \
                adjust_time=0"""
            
            subprocess.run(cmd, shell=True, capture_output=True)
            print(f"  ✅ {device['name']} (delay: {delay_ms}ms)")
        
        # Establecer como default
        subprocess.run(['pactl', 'set-default-sink', self.virtual_sink_name], 
                      capture_output=True)
        
        self.virtual_sink_active = True
        
        # Iniciar thread de recalibración automática
        if not self.recalibrate_thread or not self.recalibrate_thread.is_alive():
            self.auto_recalibrate = True
            self.recalibrate_thread = threading.Thread(target=self.auto_recalibrate_loop)
            self.recalibrate_thread.daemon = True
            self.recalibrate_thread.start()
        
        return True
    
    def destroy_virtual_sink(self):
        """Elimina virtual sink"""
        # Detener recalibración automática
        self.auto_recalibrate = False
        
        result = subprocess.run(['pactl', 'list', 'modules', 'short'], 
                              capture_output=True, text=True)
        
        for line in result.stdout.split('\n'):
            if 'module-null-sink' in line or 'module-loopback' in line:
                module_id = line.split()[0]
                subprocess.run(['pactl', 'unload-module', module_id], 
                             capture_output=True)
        
        # Restaurar sink default
        result = subprocess.run(['pactl', 'list', 'sinks', 'short'], 
                              capture_output=True, text=True)
        
        for line in result.stdout.split('\n'):
            if 'alsa_output' in line:
                parts = line.split('\t')
                if len(parts) >= 2:
                    subprocess.run(['pactl', 'set-default-sink', parts[1]])
                    break
        
        self.virtual_sink_active = False
        return True
    
    def auto_recalibrate_loop(self):
        """Loop de recalibración automática cada 60 segundos"""
        print("🔄 Auto-recalibración activada (cada 60s)")
        
        while self.auto_recalibrate and self.virtual_sink_active:
            time.sleep(60)  # Esperar 1 minuto
            
            if not self.auto_recalibrate or not self.virtual_sink_active:
                break
            
            print("🔄 Recalibrando virtual sink...")
            
            # Recrear loopbacks con latencias actualizadas
            devices = self.get_bluetooth_devices()
            connected = [d for d in devices if d['connected']]
            
            if not connected:
                continue
            
            # Destruir solo loopbacks (no el sink virtual)
            result = subprocess.run(['pactl', 'list', 'modules', 'short'], 
                                  capture_output=True, text=True)
            
            for line in result.stdout.split('\n'):
                if 'module-loopback' in line:
                    module_id = line.split()[0]
                    subprocess.run(['pactl', 'unload-module', module_id], 
                                 capture_output=True)
            
            # Recrear loopbacks
            latencies = [d['latency_ms'] or 0 for d in connected]
            max_latency = max(latencies) if latencies else 0
            
            for device in connected:
                delay_ms = max_latency - (device['latency_ms'] or 0)
                
                cmd = f"""pactl load-module module-loopback \
                    source={self.virtual_sink_name}.monitor \
                    sink={device['sink_name']} \
                    latency_msec={delay_ms} \
                    adjust_time=0"""
                
                subprocess.run(cmd, shell=True, capture_output=True)
            
            print("✅ Recalibración completada")
        
        print("⏹️  Auto-recalibración detenida")

# Instancia global
manager = UnifiedAudioManager()

# ==================== RUTAS WEB ====================

@app.route('/')
def index():
    return render_template('dashboard.html')

# --- BLUETOOTH ---

@app.route('/api/controllers')
def get_controllers():
    return jsonify(manager.get_controllers())

@app.route('/api/devices')
def get_devices():
    return jsonify(manager.get_bluetooth_devices())

@app.route('/api/connect', methods=['POST'])
def connect_device():
    data = request.json
    success = manager.connect_device(data['mac'], data.get('controller', 'hci0'))
    return jsonify({'success': success})

@app.route('/api/disconnect', methods=['POST'])
def disconnect_device():
    data = request.json
    success = manager.disconnect_device(data['mac'])
    return jsonify({'success': success})

# --- VOLUMEN ---

@app.route('/api/volume/set', methods=['POST'])
def set_volume():
    data = request.json
    success = manager.set_sink_volume(data['sink_name'], data['volume'])
    return jsonify({'success': success})

# --- CALIBRACIÓN MANUAL ---

@app.route('/api/calibrate/start', methods=['POST'])
def start_calibration():
    data = request.json
    start_time = manager.play_calibration_beep(data['mac'])
    
    if start_time:
        return jsonify({'success': True, 'start_time': start_time})
    return jsonify({'success': False, 'error': 'Device not connected'}), 400

@app.route('/api/calibrate/save', methods=['POST'])
def save_calibration():
    data = request.json
    success = manager.save_calibration(data['mac'], data['latency_ms'])
    return jsonify({'success': success})

# --- CALIBRACIÓN AUTOMÁTICA ---

@app.route('/api/calibrate/auto', methods=['POST'])
def auto_calibrate():
    data = request.json
    result = manager.auto_calibrate_acoustic(data['mac'])
    return jsonify(result)

# --- VIRTUAL SINK ---

@app.route('/api/virtualsink/status')
def virtualsink_status():
    active = manager.is_virtual_sink_active()
    devices = manager.get_bluetooth_devices()
    connected = [d for d in devices if d['connected']]
    
    return jsonify({
        'active': active,
        'devices_count': len(connected),
        'auto_recalibrate': manager.auto_recalibrate
    })

@app.route('/api/virtualsink/start', methods=['POST'])
def virtualsink_start():
    success = manager.create_virtual_sink()
    return jsonify({'success': success})

@app.route('/api/virtualsink/stop', methods=['POST'])
def virtualsink_stop():
    success = manager.destroy_virtual_sink()
    return jsonify({'success': success})

if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("🎛️  AUDIO SYNC DASHBOARD")
    print("=" * 60)
    print("\n📱 Abrí en tu navegador:")
    print("   http://localhost:5000")
    print("\n✨ Nuevas funcionalidades:")
    print("   • Calibración automática por correlación acústica")
    print("   • Recalibración automática cada 60 segundos")
    print("   • Control de volumen individual")
    print("\n⏸️  Presiona Ctrl+C para detener\n")
    
    app.run(host='0.0.0.0', port=5000, debug=True)

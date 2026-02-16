import numpy as np
import wave
import struct

def generate_beep(filename='beep.wav', frequency=880, duration=0.3, sample_rate=44100):
    """Genera un beep simple"""
    
    # Generar señal senoidal
    t = np.linspace(0, duration, int(sample_rate * duration))
    signal = np.sin(2 * np.pi * frequency * t)
    
    # Aplicar fade in/out para evitar clicks
    fade_samples = int(sample_rate * 0.01)  # 10ms fade
    fade_in = np.linspace(0, 1, fade_samples)
    fade_out = np.linspace(1, 0, fade_samples)
    
    signal[:fade_samples] *= fade_in
    signal[-fade_samples:] *= fade_out
    
    # Normalizar a 16-bit
    signal = np.int16(signal * 32767 * 0.5)  # 50% volumen
    
    # Guardar como WAV
    with wave.open(filename, 'w') as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(signal.tobytes())
    
    print(f"✅ Beep generado: {filename}")
    print(f"   Frecuencia: {frequency}Hz")
    print(f"   Duración: {duration}s")

if __name__ == "__main__":
    # Generar beep
    generate_beep('beep.wav', frequency=880, duration=0.3)
    
    # También generar uno más grave para confirmación
    generate_beep('beep_low.wav', frequency=440, duration=0.2)
    
    print("\n🎵 Archivos generados:")
    print("   - beep.wav (agudo, para calibración)")
    print("   - beep_low.wav (grave, para confirmación)")

"""Sonidos de la intro del Capítulo 01 (24-dic-2026), hechos con ruido filtrado: el «zoom» al atravesar una cresta de nube y el viento cortante de un dragón que pasa.
   node tools/blender/run.mjs tools/blender/intro/sounds.py -- carpeta_de_salida"""
import sys, os, wave, numpy as np
out = sys.argv[sys.argv.index('--') + 1]; os.makedirs(out, exist_ok=True); SR = 48000
def shaped(seed, secs, center, width, gain, low=0.0):
    """Ruido con una banda que se mueve: center(t) Hz, width en octavas, gain(t); low: cuánto grave queda debajo."""
    r = np.random.default_rng(seed); n = int(secs * SR); N = 1024; hop = 256
    x = r.standard_normal(n + 2 * N); y = np.zeros_like(x); win = np.hanning(N); fr = np.fft.rfftfreq(N, 1 / SR) + 1e-3
    for i in range(0, len(x) - N, hop):
        t = np.clip((i + N / 2 - N) / SR, 0, secs); c = center(t)
        m = np.exp(-0.5 * (np.log2(fr / c) / width) ** 2) + low * (fr < 220) * (fr > 35)
        y[i:i + N] += np.fft.irfft(np.fft.rfft(x[i:i + N] * win) * m) * win * gain(t)
    y = y[N:N + n]; return y
def thump(secs, at, f0, f1, decay):
    t = np.arange(int(secs * SR)) / SR; u = np.maximum(t - at, 0); f = f1 + (f0 - f1) * np.exp(-u * 14)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-u / decay) * (t >= at) * np.minimum(1, u / 0.004)
def bump(t, at, up, down): return np.exp(-((t - at) / (up if t < at else down)) ** 2) if t < at else np.exp(-(t - at) / down)
def norm(x): return x / np.abs(x).max()
def save(name, l, r, peak):
    s = np.stack([l, r], -1); s = np.tanh(s / np.abs(s).max() * 1.5) / np.tanh(1.5) * peak
    k = int(0.03 * SR); s[-k:] *= np.linspace(1, 0, k)[:, None]; s[:96] *= np.linspace(0, 1, 96)[:, None]
    with wave.open(os.path.join(out, name), 'wb') as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((s * 32767).astype('<i2').tobytes())
    print('SOUND', name, round(len(s) / SR, 2), 's rms', round(float(np.sqrt((s ** 2).mean())), 3))
# «zoom»: crece en 0,28 s, golpe sordo al entrar en la nube y cola de aire apagado
for i in range(3):
    S = 1.25; at = 0.28; k = 1 + 0.12 * (i - 1)
    c = lambda t: k * (350 + 1900 * np.exp(-((t - at) / 0.16) ** 2) + 250 * (t > at) * np.exp(-(t - at) / 0.5)); g = lambda t: bump(t, at, 0.13, 0.27)
    a, b = (norm(shaped(10 * i + j, S, c, 0.85, g, 0.9)) for j in (1, 2)); th = thump(S, at - 0.01, 105 * k, 38, 0.2) * 0.85
    save(f'cloud_zoom_0{i + 1}.wav', 0.75 * a + 0.25 * b + th, 0.25 * a + 0.75 * b + th, 0.92)
# pasada: aire que corta (agudo muy breve), caída de tono al alejarse y batir del aire; el pico, a los 0,16 s
for i in range(3):
    S = 1.7; at = 0.16; k = 1 + 0.1 * (i - 1)
    c = lambda t: k * (900 + 4300 / (1 + np.exp((t - at - 0.05) / 0.055))) * (1 if t < at + .3 else np.exp(-(t - at - .3) * .6)); g = lambda t: bump(t, at, 0.055, 0.36) * (1 - 0.3 * (0.5 + 0.5 * np.sin(2 * np.pi * 13 * t + i)) * (t > at + 0.1))
    a, b = (norm(shaped(100 + 10 * i + j, S, c, 0.7, g, 1.1)) for j in (1, 2)); th = thump(S, at - 0.015, 140 * k, 42, 0.16) * 0.9
    save(f'dragon_pass_0{i + 1}.wav', 0.7 * a + 0.3 * b + th, 0.3 * a + 0.7 * b + th, 0.95)

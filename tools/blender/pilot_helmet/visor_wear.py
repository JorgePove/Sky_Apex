"""Rayaduras y manchas del cristal de la visera: una textura que se repite sin costuras (la usan build_helmet.py y el cristal en Unity).

Uso:  node tools/blender/run.mjs tools/blender/pilot_helmet/visor_wear.py [-- --res 2048] [--seed 7]
Guarda:  <BLENDER_PROYECTOS>/pilot_helmet_textures/Visor_Wear.png
Canales (lineales): R rayaduras y picaduras, G manchas y polvo, B y A la dirección de cada rayadura (0,5 + 0,5 · R · (cos 2a, sin 2a)), para que en el
juego brillen las que quedan de través al sol. El centro de la textura es el centro del cristal de delante: ahí, casi limpio."""
import os, struct, sys, zlib
import numpy as np
from math import pi
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def opt(n, d): return int(A[A.index(n) + 1]) if n in A else d
R = opt('--res', 2048); K = R / 2048; rng = np.random.default_rng(opt('--seed', 7))
I = np.zeros(R * R, np.float32); C = np.zeros((R * R, 2), np.float32)
G = np.stack(np.meshgrid(np.arange(-3, 4), np.arange(-3, 4)), -1).reshape(-1, 2)

def calm(p, r0=330, r1=980):
    """0 en el centro (delante de los ojos), 1 lejos."""
    d = np.hypot(*(p - R / 2).T) / K; t = np.clip((d - r0) / (r1 - r0), 0, 1); return t * t * (3 - 2 * t)

def splat(p, val, width, ang):
    q = np.floor(p).astype(int)[:, None] + G[None]; d2 = ((q + 0.5 - p[:, None]) ** 2).sum(-1); w = (val[:, None] * np.exp(-d2 / (2 * (width * K) ** 2))).ravel()
    i = ((q[..., 1] % R) * R + q[..., 0] % R).ravel(); a = np.repeat(ang, len(G)); ok = w > 0.004; i, w, a = i[ok], w[ok], a[ok]
    o = np.argsort(-w, kind='stable'); u, f = np.unique(i[o], return_index=True); w, a = w[o][f], a[o][f]
    m = w > I[u]; u, w, a = u[m], w[m], a[m]; I[u] = w; C[u] = np.stack([np.cos(2 * a), np.sin(2 * a)], -1) * w[:, None]

def scratch(p0, ang, length, strength, width, bend=0.0, jitter=0.0, quiet=1.0):
    n = max(6, int(length * K / 0.4)); t = np.linspace(0, 1, n); a = ang + bend * (t - 0.5) + jitter * np.cumsum(rng.normal(0, 1, n)) / np.sqrt(n)
    p = np.asarray(p0) + np.cumsum(np.stack([np.cos(a), np.sin(a)], -1) * 0.4, 0)
    taper = np.clip(np.minimum(t, 1 - t) * rng.uniform(3, 9), 0, 1)
    k = max(3, int(n / rng.uniform(18, 60))); skip = np.interp(t, np.linspace(0, 1, k), rng.uniform(0.25, 1.0, k))         # a trozos marca más
    splat(p, strength * taper * skip * (1 - quiet + quiet * calm(p)), width, a)

anywhere = lambda: rng.uniform(0, R, 2)
for _ in range(16):                                                        # pasadas de un trapo: arcos finísimos casi paralelos
    c, a, b = anywhere(), rng.uniform(0, 2 * pi), rng.uniform(-1.3, 1.3); nrm = np.array([-np.sin(a), np.cos(a)]); spread = rng.uniform(60, 170) * K
    for _ in range(rng.integers(9, 22)): scratch(c + nrm * rng.normal(0, spread) + rng.normal(0, 40 * K, 2), a + rng.normal(0, 0.05), rng.uniform(180, 620), rng.uniform(0.10, 0.26), 0.5, b, quiet=0.80)
for _ in range(230): scratch(anywhere(), rng.uniform(0, 2 * pi), rng.uniform(50, 420), rng.uniform(0.12, 0.40), 0.5, rng.normal(0, 0.35), quiet=0.80)
for _ in range(38): scratch(anywhere(), rng.uniform(0, 2 * pi), rng.uniform(150, 760), rng.uniform(0.40, 0.75), rng.uniform(0.6, 0.85), rng.normal(0, 0.30), 0.06, quiet=0.95)
for _ in range(9): scratch(anywhere(), rng.uniform(0, 2 * pi), rng.uniform(110, 420), 1.0, rng.uniform(0.95, 1.3), rng.normal(0, 0.20), 0.12, quiet=1.0)
pits = rng.uniform(0, R, (420, 2)); splat(pits, rng.uniform(0.15, 0.9, 420) * (0.25 + 0.75 * calm(pits)), 0.8, rng.uniform(0, 2 * pi, 420))   # picaduras
I, C = I.reshape(R, R), C.reshape(R, R, 2)

# --- manchas: ruido repetible hecho en frecuencias
f = np.fft.fftfreq(R) * R; FX, FY = np.meshgrid(f, f)
def noise(s0, power=1.4, ang=0.0, stretch=1.0):
    u, v = FX * np.cos(ang) + FY * np.sin(ang), -FX * np.sin(ang) + FY * np.cos(ang); r = np.hypot(u * stretch, v)
    n = np.fft.ifft2(np.fft.fft2(rng.normal(0, 1, (R, R))) * np.exp(-(r / s0) ** 2) / (1 + r) ** power).real; return (n - n.mean()) / n.std()
step = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
haze = step(noise(60, 1.2), -0.2, 3.4) * (0.65 + 0.35 * step(noise(260, 0.6), -1.5, 1.5))
wipe = step(noise(240, 0.6, 0.5, 9), 0.6, 3.6) * step(noise(9), 0.0, 1.8) + step(noise(240, 0.6, -0.9, 7), 0.6, 3.6) * step(noise(9), 0.2, 2.0); grain = step(noise(800, 0.15), 1.8, 3.8)
S = 0.60 * haze + 0.40 * wipe + 0.40 * grain * (0.25 + 0.75 * haze)
Y, X = np.mgrid[0:R, 0:R]
for _ in range(34):                                                        # gotas secas: el cerco, roto y desigual, marca más que el centro
    c = anywhere(); r = np.clip(rng.lognormal(2.5, 0.5), 5, 34) * K; dx, dy = (X - c[0] + R / 2) % R - R / 2, (Y - c[1] + R / 2) % R - R / 2
    th = np.arctan2(dy, dx); o = 1 + 0.10 * np.cos(th - rng.uniform(0, 6))
    for h in range(2, 9): o = o + rng.normal(0, 0.10 / h) * np.cos(h * th + rng.uniform(0, 6))
    d = np.hypot(dx, dy) / (r * o); gaps = np.clip(0.55 + 0.35 * np.cos(th + rng.uniform(0, 6)) + 0.25 * np.cos(3 * th + rng.uniform(0, 6)), 0, 1)
    S += rng.uniform(0.15, 0.42) * (np.where(d < 1, np.exp(-((d - 1) / 0.16) ** 2), np.exp(-((d - 1) / 0.05) ** 2)) * gaps + 0.18 * step(-d, -1, -0.6))
S = np.clip(S, 0, 1) * (0.35 + 0.65 * calm(np.stack([X, Y], -1).reshape(-1, 2)).reshape(R, R))

img = np.dstack([I, S, 0.5 + 0.5 * C[..., 0], 0.5 + 0.5 * C[..., 1]]); img = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]   # (v hacia arriba)
raw = np.concatenate([np.zeros((R, 1), np.uint8), img.reshape(R, -1)], 1).tobytes(); chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
out = os.path.join(common.PROYECTOS, 'pilot_helmet_textures', 'Visor_Wear.png'); os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', R, R, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 8)) + chunk(b'IEND', b''))
prev = np.dstack([I, I, I, S, S, S]); prev = np.concatenate([prev[..., :3], prev[..., 3:]], 1)[::-1]; p8 = (np.clip(prev, 0, 1) * 255).astype(np.uint8)   # para mirarla: rayaduras | manchas
raw = np.concatenate([np.zeros((R, 1), np.uint8), p8.reshape(R, -1)], 1).tobytes()
open(os.path.join(common.carpeta(common.SALIDA, 'pilot_helmet'), 'visor_wear_preview.png'), 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 2 * R, R, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
common.ok('%s: rayaduras %.1f %% de la superficie, media de manchas %.2f' % (out, 100 * (I > 0.1).mean(), S.mean()))

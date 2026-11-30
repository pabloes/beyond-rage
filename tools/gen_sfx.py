#!/usr/bin/env python3
"""
Generador de los efectos de sonido de Beyond Rage.

Síntesis pura con numpy: osciladores, barridos de tono, ruido filtrado con un
SVF (Chamberlin), saturación, bitcrush y eco. Ni un sample externo, así que
todo es editable y reproducible desde aquí.

    python3 tools/gen_sfx.py assets/audio/fx [tools/ref/sfx_preview.mp3]

Escribe un .mp3 mono por efecto y, con el segundo argumento, una tira con
todos seguidos (y su nombre en la consola) para repasarlos de un tirón.

El volumen final de cada efecto se ajusta en src/sfx.ts (tabla FX), no aquí:
así se retoca la mezcla sin regenerar nada.
"""
import os
import subprocess
import sys
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng(7)


# ── utilidades ────────────────────────────────────────────────────────────
def tt(dur):
    return np.arange(int(SR * dur)) / SR


def sweep(f0, f1, dur, exp=True):
    """Barrido de frecuencia, exponencial por defecto (suena más natural)."""
    t = tt(dur)
    if exp:
        return f0 * (f1 / f0) ** (t / max(dur, 1e-6))
    return f0 + (f1 - f0) * t / max(dur, 1e-6)


def osc(shape, f, dur=None, duty=0.5):
    """Oscilador con fase integrada: acepta frecuencia fija o array (barridos)."""
    f = np.asarray(f, dtype=float)
    if f.ndim == 0:
        f = np.full(len(tt(dur)), float(f))
    ph = 2 * np.pi * np.cumsum(f) / SR
    if shape == 'sine':
        return np.sin(ph)
    if shape == 'tri':
        return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1) - 1) - 1
    if shape == 'saw':
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if shape == 'square':
        return np.where(((ph / (2 * np.pi)) % 1) < duty, 1.0, -1.0)
    raise ValueError(shape)


def noise(dur):
    return rng.uniform(-1, 1, int(SR * dur))


def dec(dur, k):
    """Caída exponencial: k alto = golpe seco."""
    return np.exp(-k * tt(dur))


def ad(dur, a, d, curve=2.0):
    """Ataque lineal + caída con curva (para colas que respiran)."""
    t = tt(dur)
    env = np.ones(len(t))
    na = max(1, int(SR * a))
    env[:na] = np.linspace(0, 1, na)
    rest = len(t) - na
    if rest > 0:
        env[na:] = (1 - np.linspace(0, 1, rest)) ** curve
    return env * np.exp(-t / max(d, 1e-6) * 0.5)


def svf(x, cutoff, q=1.0, mode='lp'):
    """Filtro de variable de estado con corte modulable (escalar o array)."""
    n = len(x)
    f = np.asarray(cutoff, dtype=float)
    if f.ndim == 0:
        f = np.full(n, float(f))
    f = np.clip(f[:n], 20, SR * 0.22)
    F = np.clip(2 * np.sin(np.pi * f / SR), 0, 1.2)
    Q = 1.0 / max(q, 0.5)
    lp = bp = 0.0
    out = np.zeros(n)
    for i in range(n):
        hp = x[i] - lp - Q * bp
        bp += F[i] * hp
        lp += F[i] * bp
        out[i] = lp if mode == 'lp' else bp if mode == 'bp' else hp
    return out


def drive(x, g=2.0):
    """Saturación suave: engorda sin reventar."""
    return np.tanh(x * g) / np.tanh(g)


def crush(x, bits=5, hold=1):
    """Cuantización + diezmado: sabor de consola vieja."""
    lv = 2 ** bits
    y = np.round(x * lv) / lv
    if hold > 1:
        idx = (np.arange(len(y)) // hold) * hold
        y = y[idx]
    return y


def echo(x, delay, g=0.35, taps=3):
    """Eco por sumas (sin realimentación: estable y corto)."""
    d = int(SR * delay)
    y = np.pad(x, (0, d * taps))
    for i in range(1, taps + 1):
        y[i * d:i * d + len(x)] += x * (g ** i)
    return y


def mix(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


def rev(x, amount=0.18):
    """Cola barata: unos cuantos ecos cortos y densos."""
    y = x.copy()
    for d, g in ((0.017, 0.5), (0.029, 0.38), (0.041, 0.28), (0.063, 0.2)):
        y = mix(y, np.pad(x * g * amount * 3, (int(SR * d), 0)))
    return y


def nf(semis, base=440.0):
    return base * 2 ** (semis / 12)


# ── efectos ───────────────────────────────────────────────────────────────
def s_pulse():
    """Disparo de energía: pulso breve y seco (cian)."""
    d = 0.10
    f = sweep(620, 180, d)
    edge = svf(osc('square', f), 1050)
    body = drive(osc('sine', f) * 0.75 + edge * 0.20, 1.1)
    transient = svf(noise(0.025), 1600) * dec(0.025, 135)
    return mix(body * dec(d, 36), transient * 0.18)


def s_cannon():
    """Cañonazo cargado: golpe grave y seco (magenta)."""
    d = 0.30
    sub = osc('sine', sweep(135, 48, d))
    mid = svf(osc('saw', sweep(300, 75, d)), 650)
    body = drive(sub * 0.80 + mid * 0.30, 1.2)
    transient = svf(noise(0.05), 1050) * dec(0.05, 85)
    return mix(body * dec(d, 15), transient * 0.25)


def s_charge():
    """Carga del guantelete: chirrido que sube mientras mantienes el botón."""
    d = 1.4
    t = tt(d)
    f = sweep(115, 600, d)
    vib = 1 + 0.025 * np.sin(2 * np.pi * (5 + 14 * t / d) * t)
    tone = osc('saw', f * vib, d) * 0.5 + osc('square', f * 1.5 * vib, d) * 0.22
    tone = svf(tone, sweep(520, 4600, d), 1.7, 'lp')
    hiss = svf(noise(d), sweep(900, 6500, d), 2.2, 'bp') * 0.22
    return (tone + hiss) * (t / d) ** 1.4


def s_ready():
    """Aviso de cañón listo: dos pips brillantes."""
    pip = lambda f, d=0.055: osc('square', f, d) * dec(d, 45) * 0.5
    return mix(pip(1500), np.pad(pip(2250), (int(SR * 0.055), 0)))


def s_jump():
    """Salto: barrido ascendente con un soplo de aire."""
    d = 0.26
    tone = osc('square', sweep(230, 760, d), d, duty=0.35) * dec(d, 13) * 0.5
    air = svf(noise(d), sweep(1200, 5200, d), 1.4, 'bp') * ad(d, 0.01, 0.1) * 0.3
    return mix(tone, air)


def s_djump():
    """Doble salto: más agudo y con brillo (dos cuadradas desafinadas)."""
    d = 0.3
    f = sweep(420, 1250, d)
    tone = (osc('square', f, d, duty=0.4) + osc('square', f * 1.01, d, duty=0.6)) * 0.3
    sh = osc('sine', sweep(2400, 4800, d), d) * dec(d, 16) * 0.2
    return mix(tone * dec(d, 11), sh, svf(noise(d), 3000, 1.2, 'bp') * dec(d, 20) * 0.25)


def s_land():
    """Aterrizaje: golpe sordo corto."""
    d = 0.2
    thump = osc('sine', sweep(130, 55, d), d) * dec(d, 22)
    dust = svf(noise(0.09), 900, 1.0, 'lp') * dec(0.09, 30) * 0.5
    return drive(mix(thump, dust), 1.6)


def s_hurt():
    """Daño al héroe: zumbido roto y bitcrusheado."""
    d = 0.36
    tone = osc('square', sweep(330, 165, d), d, duty=0.3) * dec(d, 9)
    tone = crush(tone, bits=3, hold=3)
    grit = svf(noise(d), sweep(2200, 500, d), 1.6, 'bp') * dec(d, 12) * 0.55
    return drive(mix(tone * 0.7, grit), 2.4)


def s_death():
    """Caes: descenso largo con bamboleo y cola oscura."""
    d = 1.5
    t = tt(d)
    wob = 1 + 0.06 * np.sin(2 * np.pi * 7 * t)
    tone = osc('saw', sweep(420, 48, d) * wob, d) * 0.45
    tone = svf(tone, sweep(2600, 180, d), 1.5, 'lp')
    pad = (osc('sine', sweep(210, 52, d), d) + osc('sine', sweep(209, 51, d), d)) * 0.2
    x = mix(tone, pad) * ad(d, 0.01, 0.9, 1.6)
    return mix(x, rev(x, 0.22) * 0.5)


def s_hit():
    """Impacto en enemigo: metalazo corto e inarmónico."""
    d = 0.15
    parts = sum(osc('square', f, d) * dec(d, k) for f, k in ((1870, 34), (2630, 44), (3910, 60)))
    clack = svf(noise(0.05), 3400, 1.8, 'bp') * dec(0.05, 70)
    return drive(mix(parts * 0.2, clack * 0.8), 2.0)


def s_die_bat():
    """Muere el murciélago: chillido que cae y pop."""
    d = 0.42
    screech = osc('saw', sweep(1900, 380, d), d) * dec(d, 10) * 0.45
    screech = svf(screech, sweep(5200, 900, d), 2.0, 'bp')
    pop = svf(noise(0.12), sweep(2600, 400, 0.12), 1.2, 'lp') * dec(0.12, 26)
    return mix(screech, pop * 0.7, osc('sine', sweep(300, 90, 0.18), 0.18) * dec(0.18, 18) * 0.4)


def s_die_viper():
    """Muere la víbora: cortocircuito eléctrico con chasquidos."""
    d = 0.5
    gate = (rng.uniform(0, 1, int(SR * d)) > 0.55).astype(float)
    fizz = svf(noise(d) * gate, sweep(4200, 700, d), 2.6, 'bp') * dec(d, 7)
    zap = osc('square', sweep(900, 140, d), d, duty=0.2) * dec(d, 11) * 0.35
    return drive(mix(fizz, zap), 2.6)


def s_die_spitter():
    """Muere la flor: estallido húmedo con burbujeo."""
    d = 0.6
    burst = svf(noise(d), sweep(1800, 180, d), 1.1, 'lp') * dec(d, 7)
    t = tt(d)
    bub = osc('sine', sweep(320, 70, d) * (1 + 0.25 * np.sin(2 * np.pi * 11 * t)), d) * dec(d, 6) * 0.5
    return drive(mix(burst, bub), 1.8)


def s_bat_dive():
    """El murciélago se lanza: chillido ascendente con trémolo."""
    d = 0.36
    t = tt(d)
    trem = 0.6 + 0.4 * np.sin(2 * np.pi * 26 * t)
    cry = osc('saw', sweep(520, 1600, d), d) * trem * 0.4
    cry = svf(cry, sweep(1800, 6000, d), 2.4, 'bp')
    return cry * ad(d, 0.02, 0.2, 1.2)


def s_viper_charge():
    """Aviso de la víbora: zumbido resonante que crece antes del rayo."""
    d = 0.88
    t = tt(d)
    tone = osc('saw', sweep(190, 950, d), d) * 0.4
    tone = svf(tone, sweep(700, 5200, d), 3.0, 'bp')
    tick = (np.sin(2 * np.pi * (8 + 30 * t / d) * t) > 0.8).astype(float)
    return (tone + svf(noise(d) * tick, 3600, 2.2, 'bp') * 0.2) * (t / d) ** 1.2


def s_viper_beam():
    """Rayo verde: zap troceado."""
    d = 0.38
    t = tt(d)
    gate = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 70 * t))
    core = osc('square', sweep(1500, 520, d), d, duty=0.45) * gate * 0.4
    core = svf(core, sweep(6500, 1600, d), 2.0, 'lp')
    hiss = svf(noise(d), sweep(5000, 1200, d), 2.4, 'bp') * dec(d, 5) * 0.4
    x = drive(mix(core, hiss), 2.2)
    return mix(x, echo(x, 0.075, 0.3, 2) * 0.35)


def s_spit():
    """La flor lanza la bomba: mortero con escupitajo."""
    d = 0.26
    thump = osc('sine', sweep(150, 65, d), d) * dec(d, 20)
    puff = svf(noise(0.14), sweep(900, 3200, 0.14), 1.6, 'bp') * ad(0.14, 0.005, 0.06) * 0.5
    return drive(mix(thump, puff), 1.8)


def s_boom():
    """Explosión de la bomba: ruido que se cierra, sub que cae y cola."""
    d = 0.9
    body = svf(noise(d), sweep(4200, 120, d), 1.0, 'lp') * dec(d, 5)
    sub = osc('sine', sweep(110, 32, d), d) * dec(d, 4) * 0.9
    crackle = svf(noise(d) * (rng.uniform(0, 1, int(SR * d)) > 0.7), 2600, 2.0, 'bp') * dec(d, 9) * 0.3
    x = drive(mix(body, sub, crackle), 2.0)
    return mix(x, rev(x, 0.25) * 0.45)


def s_door():
    """Se abre la puerta del boss: la piedra baja y suena el acorde cian."""
    d = 2.3
    t = tt(d)
    rumble = svf(noise(d), sweep(70, 260, d), 1.2, 'lp') * (t / d) ** 0.8 * 0.9
    sub = osc('sine', sweep(28, 85, d), d) * (t / d) * 0.8
    servo = osc('saw', sweep(90, 150, d), d) * 0.12 * (t / d)
    chime = np.zeros(0)
    for i, s in enumerate((4, 11, 16)):  # E5 · B5 · E6
        c = osc('sine', nf(s), 1.0) * dec(1.0, 3.2) * 0.3
        chime = mix(chime, np.pad(c, (int(SR * (1.35 + i * 0.07)), 0)))
    x = mix(drive(mix(rumble, sub, servo), 1.6), chime)
    return mix(x, rev(x, 0.2) * 0.4)


def s_victory():
    """Fase superada: arpegio y acorde con eco."""
    notes = (0, 4, 7, 12)  # A · C# · E · A
    arp = np.zeros(0)
    for i, s in enumerate(notes):
        n = 0.14
        v = (osc('square', nf(s + 12), n, duty=0.45) * 0.3 + osc('sine', nf(s + 24), n) * 0.12) * dec(n, 11)
        arp = mix(arp, np.pad(v, (int(SR * 0.11 * i), 0)))
    chord = np.zeros(0)
    for s in notes:
        c = (osc('saw', nf(s + 12), 1.4) * 0.16 + osc('saw', nf(s + 12) * 1.005, 1.4) * 0.16) * ad(1.4, 0.03, 0.8, 1.4)
        chord = mix(chord, c)
    chord = svf(chord, sweep(1200, 4200, 1.4), 1.2, 'lp')
    x = mix(echo(arp, 0.11, 0.3, 2), np.pad(chord, (int(SR * 0.44), 0)))
    return mix(x, rev(x, 0.22) * 0.45)


def s_click():
    """Click de la UI."""
    d = 0.07
    return mix(osc('square', 1250, d, duty=0.3) * dec(d, 60) * 0.4,
               svf(noise(0.03), 4200, 1.6, 'bp') * dec(0.03, 90) * 0.5)


def s_alert():
    """Entras en zona nueva: dos tonos de aviso."""
    pip = lambda f: (osc('square', f, 0.13, duty=0.4) * 0.35 + osc('sine', f * 2, 0.13) * 0.12) * ad(0.13, 0.008, 0.07)
    x = mix(pip(nf(-5)), np.pad(pip(nf(-12)), (int(SR * 0.16), 0)))
    return mix(x, echo(x, 0.14, 0.25, 2) * 0.4)


def slow_rand(dur, rate=12):
    """Ruido lento interpolado: temblor de laringe, trémolos irregulares."""
    n = int(SR * dur)
    k = max(2, int(dur * rate))
    pts = rng.uniform(-1, 1, k + 1)
    return np.interp(np.linspace(0, k, n), np.arange(k + 1), pts)


def growl(dur, f0a, f0b, formants, jitter=0.07, rasp=0.3, q=4.0, g=2.6):
    """Rugido: fuente glotal con temblor pasada por formantes móviles.

    `formants` = [(Hz inicial, Hz final, peso)]. Es lo que separa un rugido de
    un zumbido: la "garganta" se mueve mientras cae el tono.
    """
    f0 = sweep(f0a, f0b, dur) * np.clip(1 + jitter * slow_rand(dur, 16), 0.6, 1.6)
    src = (osc('saw', f0, dur) * 0.7
           + osc('square', f0 * 0.5, dur, duty=0.3) * 0.3
           + noise(dur) * rasp)
    out = np.zeros(int(SR * dur))
    for fa, fb, w in formants:
        out += svf(src, sweep(fa, fb, dur), q, 'bp') * w
    return drive(out, g)


def whoosh(dur, fa, fb, q=1.6, peak=0.45):
    """Barrido de aire: ruido en banda que pasa de largo."""
    t = tt(dur)
    env = np.exp(-((t / dur - peak) ** 2) / (2 * 0.16 ** 2))
    return svf(noise(dur), sweep(fa, fb, dur), q, 'bp') * env


def s_step():
    """Pisada del héroe sobre la piedra: ligera, nada de botas militares."""
    d = 0.13
    tap = svf(noise(d), sweep(1600, 420, d), 1.2, 'lp') * dec(d, 42)
    thump = osc('sine', sweep(118, 70, d), d) * dec(d, 34) * 0.5
    grit = svf(noise(0.04), 3200, 2.2, 'bp') * dec(0.04, 90) * 0.2
    return mix(tap, thump, grit)


def dark(x, cutoff, q=0.8):
    """Tapa los agudos: un bicho de 2,6 m no suena a avispa."""
    return svf(x, cutoff, q, 'lp')


# ── WOLX, el jefe de la sala del trono ────────────────────────────────────
def s_boss_roar():
    """Rugido de presentación: lo que suena mientras la cámara lo encuadra."""
    d = 2.4
    r = growl(d, 88, 58, [(380, 250, 0.6), (950, 680, 0.3), (2300, 1500, 0.09)], rasp=0.28)
    r = dark(r, 2000) * ad(d, 0.22, 1.5, 1.1)
    chest = osc('sine', sweep(62, 38, d), d) * ad(d, 0.15, 1.2, 1.2) * 0.5
    return mix(r, chest, rev(mix(r, chest), 0.3) * 0.5)


def s_boss_rage():
    """Fase 2: el tono SUBE (más agudo = más rabia) y satura más."""
    d = 1.9
    r = growl(d, 105, 150, [(520, 760, 0.5), (1250, 1750, 0.35), (2900, 3600, 0.2)],
              jitter=0.1, rasp=0.45, g=3.4)
    scr = svf(osc('saw', sweep(900, 1500, d), d), sweep(2600, 4600, d), 3.0, 'bp') * ad(d, 0.1, 1.0) * 0.16
    x = mix(dark(r, 3400) * ad(d, 0.12, 1.2, 1.0), scr)
    return mix(x, rev(x, 0.25) * 0.45)


def s_boss_grunt():
    """Gruñido corto: se tambalea al acumular golpes."""
    d = 0.5
    return dark(growl(d, 105, 68, [(420, 300, 0.55), (1000, 760, 0.3)], rasp=0.35), 2400) * ad(d, 0.03, 0.3, 1.4)


def s_boss_swing():
    """Puñetazo al aire: el brazo pasa de largo."""
    d = 0.34
    return mix(dark(whoosh(d, 320, 1700, 1.5), 2600) * 1.0,
               svf(noise(d), sweep(140, 320, d), 1.0, 'lp') * ad(d, 0.05, 0.12) * 0.5)


def s_boss_dash():
    """Embestida: retumbe que crece mientras cruza la sala."""
    d = 0.95
    t = tt(d)
    rumble = svf(noise(d), sweep(90, 200, d), 1.2, 'lp') * (0.4 + 0.6 * t / d)
    g = growl(d, 95, 80, [(300, 380, 0.4), (780, 900, 0.22)], rasp=0.5, g=3.0) * 0.5
    return dark(drive(mix(rumble, g, whoosh(d, 250, 900, 1.2) * 0.4), 1.8), 1400)


def s_boss_step():
    """Pisada: 300 kg de Wolx contra la piedra."""
    d = 0.24
    thump = osc('sine', sweep(58, 30, d), d) * dec(d, 16)
    crunch = svf(noise(0.1), sweep(900, 220, 0.1), 1.1, 'lp') * dec(0.1, 28) * 0.45
    tick = svf(noise(0.03), 1600, 2.0, 'bp') * dec(0.03, 80) * 0.25
    return drive(mix(thump, crunch, tick), 1.7)


def s_boss_wall():
    """Se estrella contra el muro y queda aturdido (ventana de daño doble)."""
    d = 1.05
    crash = svf(noise(d), sweep(6000, 150, d), 1.0, 'lp') * dec(d, 6)
    sub = osc('sine', sweep(95, 26, d), d) * dec(d, 3.5)
    ring = sum(osc('sine', f, d) * dec(d, k) * w
               for f, k, w in ((430, 7, 0.18), (910, 9, 0.12), (1570, 12, 0.08)))
    x = drive(mix(crash, sub, ring), 2.2)
    return mix(x, rev(x, 0.3) * 0.5)


def s_boss_leap():
    """Salta: impulso y aire."""
    d = 0.5
    g = growl(0.3, 120, 90, [(500, 380, 0.5)], rasp=0.4) * dec(0.3, 9) * 0.6
    return mix(dark(whoosh(d, 260, 1600, 1.4, 0.55), 2600), g)


def s_boss_slam():
    """Cae y suelta las dos ondas por el suelo."""
    d = 1.3
    sub = osc('sine', sweep(92, 22, d), d) * dec(d, 3)
    hit = svf(noise(d), sweep(3200, 90, d), 1.0, 'lp') * dec(d, 7)
    tail = svf(noise(d), 130, 1.4, 'lp') * dec(d, 2.4) * 0.7
    wub = osc('sine', sweep(240, 60, 0.5), 0.5) * dec(0.5, 6) * 0.4  # la onda saliendo
    x = drive(mix(sub, hit, tail, wub), 2.4)
    return mix(x, rev(x, 0.32) * 0.55)


def s_boss_beam_wind():
    """Carga el rayo en la boca: energía que sube."""
    d = 0.95
    t = tt(d)
    cluster = sum(osc('sine', sweep(a, b, d), d) * w
                  for a, b, w in ((120, 420, 0.4), (181, 640, 0.3), (247, 930, 0.2)))
    hiss = svf(noise(d), sweep(700, 4200, d), 2.4, 'bp') * 0.3
    sub = osc('sine', sweep(40, 85, d), d) * 0.5
    return (cluster + hiss + sub) * (t / d) ** 1.3


def s_boss_beam():
    """El rayo rojo: zumbido pesado y sostenido (0,6 s de daño)."""
    d = 0.78
    t = tt(d)
    am = 0.75 + 0.25 * np.sign(np.sin(2 * np.pi * 62 * t))
    core = osc('saw', sweep(175, 150, d), d) * am * 0.55
    core = svf(core, sweep(3000, 2200, d), 1.4, 'lp')
    bright = svf(noise(d), sweep(3600, 2600, d), 2.2, 'bp') * 0.18
    sub = osc('sine', 58, d) * 0.45
    x = dark(drive(mix(core, bright, sub), 2.2), 2400) * ad(d, 0.02, 0.6, 0.6)
    return mix(x, rev(x, 0.2) * 0.35)


def s_boss_hit():
    """Tu disparo contra Wolx: carne acorazada, no chatarra."""
    d = 0.28
    thump = osc('sine', sweep(190, 85, d), d) * dec(d, 15)
    clank = sum(osc('square', f, d) * dec(d, k) * w for f, k, w in ((1130, 26, 0.12), (1690, 34, 0.08)))
    crunch = svf(noise(0.09), sweep(2400, 600, 0.09), 1.4, 'bp') * dec(0.09, 40) * 0.6
    return drive(mix(thump, clank, crunch), 2.0)


def s_boss_crit():
    """Le pegas aturdido: daño doble, y se oye."""
    d = 0.38
    crunch = svf(noise(0.12), sweep(4200, 700, 0.12), 1.3, 'bp') * dec(0.12, 26)
    bell = sum(osc('sine', f, d) * dec(d, k) * w for f, k, w in ((2050, 11, 0.22), (3070, 14, 0.14)))
    thump = osc('sine', sweep(210, 80, d), d) * dec(d, 13) * 0.8
    blip = osc('square', sweep(900, 1800, 0.1), 0.1) * dec(0.1, 30) * 0.2
    return drive(mix(crunch, bell, thump, blip), 2.2)


def s_boss_defeat():
    """Cae derrotado: el rugido se desinfla y el cuerpo golpea el suelo."""
    d = 2.8
    r = growl(d, 115, 42, [(560, 200, 0.5), (1300, 520, 0.3), (2600, 1100, 0.14)],
              jitter=0.12, rasp=0.4)
    r = dark(r, 2200) * ad(d, 0.05, 1.4, 1.3)
    body = np.pad(mix(osc('sine', sweep(80, 24, 0.7), 0.7) * dec(0.7, 5),
                      svf(noise(0.7), sweep(1800, 110, 0.7), 1.0, 'lp') * dec(0.7, 8) * 0.7),
                  (int(SR * 1.95), 0))
    x = mix(r, body * 0.9)
    return mix(x, rev(x, 0.3) * 0.5)


def s_rift():
    """Se abre la grieta por la que escapa Wolx."""
    d = 1.7
    t = tt(d)
    tear = svf(noise(d), sweep(300, 5200, d), 2.6, 'bp') * (t / d) ** 2 * 0.8
    shimmer = sum(osc('sine', sweep(a, a * 3.1, d), d) * w
                  for a, w in ((320, 0.18), (505, 0.14), (737, 0.1)))
    suck = whoosh(d, 1800, 180, 1.2, 0.8) * 0.8
    sub = osc('sine', sweep(55, 130, d), d) * (t / d) * 0.45
    x = mix(tear, shimmer * (t / d) ** 1.5, suck, sub)
    return mix(x, rev(x, 0.28) * 0.5)


# nombre → (función, sonoridad objetivo en dBFS RMS)
# Se normaliza por RMS, no por pico: así la mezcla sale equilibrada de fábrica
# y los efectos que suenan mil veces (pulse, hit) no tapan a los grandes.
# El volumen fino de cada uno se retoca en src/sfx.ts sin regenerar nada.
SFX = {
    'pulse':        (s_pulse, -23),
    'cannon':       (s_cannon, -18),
    'charge':       (s_charge, -20),
    'ready':        (s_ready, -22),
    'jump':         (s_jump, -22),
    'djump':        (s_djump, -22),
    'land':         (s_land, -22),
    'hurt':         (s_hurt, -15),
    'death':        (s_death, -14),
    'hit':          (s_hit, -18),
    'die_bat':      (s_die_bat, -18),
    'die_viper':    (s_die_viper, -18),
    'die_spitter':  (s_die_spitter, -17),
    'bat_dive':     (s_bat_dive, -20),
    'viper_charge': (s_viper_charge, -19),
    'viper_beam':   (s_viper_beam, -15),
    'spit':         (s_spit, -19),
    'boom':         (s_boom, -12),
    'door':         (s_door, -14),
    'victory':      (s_victory, -14),
    'click':        (s_click, -24),
    'alert':        (s_alert, -18),
    'step':         (s_step, -24),
    # Wolx
    'boss_roar':      (s_boss_roar, -14),
    'boss_rage':      (s_boss_rage, -13),
    'boss_grunt':     (s_boss_grunt, -17),
    'boss_swing':     (s_boss_swing, -20),
    'boss_dash':      (s_boss_dash, -16),
    'boss_step':      (s_boss_step, -19),
    'boss_wall':      (s_boss_wall, -12),
    'boss_leap':      (s_boss_leap, -19),
    'boss_slam':      (s_boss_slam, -11),
    'boss_beam_wind': (s_boss_beam_wind, -17),
    'boss_beam':      (s_boss_beam, -14),
    'boss_hit':       (s_boss_hit, -17),
    'boss_crit':      (s_boss_crit, -15),
    'boss_defeat':    (s_boss_defeat, -15),
    'rift':           (s_rift, -16),
}

# ── camas de ambiente (bucle) ─────────────────────────────────────────────
# Van en .ogg, no en .mp3: el mp3 añade silencio de códec al principio y al
# final, y el bucle se oiría dar un salto en cada vuelta.
LOOP_DUR = 12.0   # duración final del bucle
LOOP_XF = 0.6     # cola que se funde con la cabeza para que no se note la junta


def snap(f, dur=LOOP_DUR):
    """Frecuencia al múltiplo de 1/dur más cercano: así el tono cierra el ciclo."""
    return max(1, round(f * dur)) / dur


def sparks(d, n, spread, decay=300, lo=0.25):
    """Chasquidos dispersos (brasas de las antorchas)."""
    out = np.zeros(int(SR * d))
    w = int(SR * 0.014)
    env = dec(w / SR, decay)[:w]
    for _ in range(n):
        i = int(rng.integers(0, len(out) - w - 1))
        out[i:i + w] += env * rng.uniform(lo, 1.0)
    return svf(out, spread, 2.0, 'bp')


def l_corridor():
    """Pasillo del castillo: viento en la piedra, zumbido grave y brasas."""
    d = LOOP_DUR + LOOP_XF
    t = tt(d)
    slow = np.sin(2 * np.pi * snap(1 / 12) * t)
    drift = 0.5 + 0.5 * slow
    wind = svf(noise(d), 300 + 520 * drift, 1.0, 'lp') * (0.35 + 0.65 * drift) * 0.55
    whistle = svf(noise(d), 560 + 120 * np.sin(2 * np.pi * snap(1 / 6) * t), 6.0, 'bp') * 0.3
    drone = (osc('sine', snap(55), d) * 0.3 + osc('sine', snap(82.5), d) * 0.14
             + osc('sine', snap(110), d) * 0.07)
    pad = svf(osc('saw', snap(165), d) * 0.05 + osc('saw', snap(247.5), d) * 0.04, 900, 1.2, 'lp')
    pad = pad * (0.6 + 0.4 * np.sin(2 * np.pi * snap(0.25) * t))
    return mix(wind, whistle, drone, pad, sparks(d, int(d * 9), 2600) * 0.45)


def l_throne():
    """Sala del trono: sin viento, zumbido más grave y un latido cada 2 s."""
    d = LOOP_DUR + LOOP_XF
    t = tt(d)
    drone = svf(osc('sine', snap(41.25), d) * 0.35 + osc('sine', snap(55), d) * 0.17
                + osc('saw', snap(82.5), d) * 0.06, 320, 1.0, 'lp')
    beat = np.zeros(int(SR * d))
    seg = osc('sine', 46, 0.38) * dec(0.38, 8)
    for k in range(int(d / 2) + 1):
        i = int(SR * 2 * k)
        if i + len(seg) < len(beat):
            beat[i:i + len(seg)] += seg * 0.45
    groan = svf(noise(d), 180 + 90 * np.sin(2 * np.pi * snap(1 / 12) * t), 5.0, 'bp') * 0.45
    air = svf(noise(d), 1400, 1.0, 'lp') * 0.09
    x = mix(drone, beat, groan, air)
    return mix(x, rev(x, 0.2)[:len(x)] * 0.3)[:len(x)]


LOOPS = {
    'amb_corridor': (l_corridor, -28),
    'amb_throne':   (l_throne, -26)
}

LONG = {'death', 'door', 'victory', 'charge',
        'boss_roar', 'boss_rage', 'boss_defeat', 'boss_beam', 'rift'}  # más bitrate: tienen tono sostenido


# ── escritura ─────────────────────────────────────────────────────────────
def finish(x, target_db, ceiling=0.92):
    """Micro-fades, fuera DC y normalizado a RMS objetivo con techo de pico.

    El techo deja aire para el sobreimpulso del mp3 (un pico a 1.0 en el wav
    sale recortado tras codificar).
    """
    x = np.asarray(x, dtype=float)
    x -= x.mean()
    n = len(x)
    fi, fo = min(64, n), min(int(SR * 0.012), n)
    x[:fi] *= np.linspace(0, 1, fi)
    x[n - fo:] *= np.linspace(1, 0, fo)
    rms = np.sqrt((x ** 2).mean())
    if rms < 1e-9:
        return x
    x = x * (10 ** (target_db / 20) / rms)
    peak = np.max(np.abs(x))
    return x * (ceiling / peak) if peak > ceiling else x


def loopify(x, xf=LOOP_XF):
    """Funde la cola con la cabeza y la recorta: el bucle cierra sin clic."""
    k = int(SR * xf)
    tail = x[len(x) - k:].copy()
    y = x[:len(x) - k].copy()
    w = np.linspace(0, 1, k)
    y[:k] = y[:k] * w + tail * (1 - w)
    return y


def finish_loop(x, target_db, ceiling=0.9):
    """Como finish() pero SIN fades: un fade rompería el bucle."""
    x = np.asarray(x, dtype=float)
    x -= x.mean()
    rms = np.sqrt((x ** 2).mean())
    if rms < 1e-9:
        return x
    x = x * (10 ** (target_db / 20) / rms)
    peak = np.max(np.abs(x))
    return x * (ceiling / peak) if peak > ceiling else x


def write_wav(path, x):
    data = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'assets/audio/fx'
    preview = sys.argv[2] if len(sys.argv) > 2 else None
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, '_tmp.wav')
    strip, total = [], 0

    for name, (fn, target) in SFX.items():
        x = finish(fn(), target)
        write_wav(tmp, x)
        mp3 = os.path.join(out, name + '.mp3')
        rate = '112k' if name in LONG else '96k'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', tmp,
                        '-c:a', 'libmp3lame', '-b:a', rate, '-ac', '1', mp3], check=True)
        size = os.path.getsize(mp3)
        total += size
        print(f'  {name:14s} {len(x) / SR:5.2f}s  {size / 1024:6.1f} KB')
        strip.append(np.pad(x, (0, int(SR * 0.35))))

    for name, (fn, target) in LOOPS.items():
        x = finish_loop(loopify(fn()), target)
        write_wav(tmp, x)
        ogg = os.path.join(out, name + '.ogg')
        # -ac 2: el codec vorbis de este ffmpeg solo acepta estéreo
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', tmp,
                        '-c:a', 'vorbis', '-strict', '-2', '-q:a', '2', '-ac', '2', ogg], check=True)
        size = os.path.getsize(ogg)
        total += size
        print(f'  {name:14s} {len(x) / SR:5.2f}s  {size / 1024:6.1f} KB  (bucle)')
        strip.append(np.pad(x[:int(SR * 4)], (0, int(SR * 0.35))))

    os.remove(tmp)
    print(f'  {"TOTAL":14s} {"":5s}   {total / 1024:6.1f} KB  ({len(SFX)} efectos + {len(LOOPS)} bucles)')

    if preview:
        os.makedirs(os.path.dirname(preview) or '.', exist_ok=True)
        write_wav(tmp, finish(np.concatenate(strip), -16))
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', tmp,
                        '-c:a', 'libmp3lame', '-b:a', '128k', '-ac', '1', preview], check=True)
        os.remove(tmp)
        print('  orden en la tira: ' + ' · '.join(list(SFX) + [f'{k} (4 s)' for k in LOOPS]))


if __name__ == '__main__':
    main()

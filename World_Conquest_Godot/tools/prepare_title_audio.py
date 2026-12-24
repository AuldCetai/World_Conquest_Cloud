"""Rebuild the original title theme 'Reeds at dawn' and interface cues.
Run with Python 3 and NumPy. No samples, soundfonts or run-time Python.
"""
from pathlib import Path
import wave
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "Assets" / "audio"
RATE = 48000
BEAT = 1.0  # 60 BPM, preserve the original tuning.
LENGTH = int(RATE * BEAT * 64)
RNG = np.random.default_rng(1400)


def time(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def filtered(t, center, width):
    """Band-limited noise for wind, bowing and room reflections."""
    bins = np.fft.rfftfreq(len(t), 1 / RATE)
    curve = np.exp(-0.5 * ((bins - center) / width)**2)
    curve[0] = 0
    signal = np.fft.irfft(np.fft.rfft(RNG.standard_normal(len(t))) * curve, n=len(t))
    return signal / np.std(signal)


def add(track, signal, when, pan):
    """Wrap decays to the beginning instead of fading at the loop point."""
    start = round(when * RATE) % len(track)
    first = min(len(track) - start, len(signal))
    both = signal[:, None] * np.sqrt([0.5 - pan / 2, 0.5 + pan / 2])
    track[start:start+first] += both[:first]
    if first < len(signal):
        track[:len(signal)-first] += both[first:]


def pluck(note, velocity, bend=0., short=False):
    """Slightly stiff strings with a wooden attack and detuned resonance."""
    t = time(.34 if short else 5.0)
    f = hz(note)
    attack = RNG.uniform(.010, .015) if short else RNG.uniform(.016, .024)
    env = np.sin(np.minimum(1, t/attack)*np.pi*.5)**2
    env *= np.sin(np.minimum(1, (t[-1]-t)/.080)*np.pi*.5)**2
    pulling = (1 - np.exp(-np.maximum(t-.13, 0.)/.05)) * np.exp(-np.maximum(t-.48, 0.)/.18)
    pitch = f * (1 + .004*np.exp(-t/.04) + bend * pulling)
    phase = np.cumsum(pitch) * (2*np.pi/RATE)
    decay = .072 if short else min(1.32, .88*(320/f)**.42)
    pos = RNG.uniform(.085, .16)
    signal = np.zeros_like(t)
    for k in range(1, 13):
        if k*f > 9700:
            break
        volume = np.sin(np.pi * k * pos) / (np.sin(np.pi * pos) * k**1.56)
        drift = k * (1 + .000043 * k*k)
        signal += volume * np.sin(phase*drift) * np.exp(-t*k**.72 / decay)
    signal += .20 * np.sin(phase*.997) * np.exp(-t/decay)
    scratch = time(.09)
    signal[:len(scratch)] += .024 * filtered(scratch, 790, 380) * np.exp(-scratch/.013)
    return signal * env * velocity


def reed(note, seconds, lift):
    """Airy solo reed with a low attack, late vibrato, and soft release."""
    t = time(seconds)
    env = np.sin(np.pi*.5*np.minimum(1, t/.29))**2
    env *= np.sin(np.pi*.5*np.minimum(1, (t[-1]-t)/.44))**2
    swell = np.minimum(1, t/.95)
    flutter = np.sin(t*2*np.pi*4.64 + .2*np.sin(t*7))
    response = .0028 * flutter * swell - .032*np.exp(-t/.09) + lift*np.exp(-t/.18)
    phase = np.cumsum(hz(note) * (1+response)) * (2*np.pi/RATE)
    tone = np.sin(phase) + .21*np.sin(phase*2+.28) + .094*np.sin(phase*3)
    breath = .018*filtered(t, 1350, 475) + .005*filtered(t, 2320, 785)
    return env*(.88 + .10*np.sin(2.4*t) + .029*flutter)*(tone + breath)


def room(mix, seconds, wet):
    """Stereo early reflections and a diffuse, gently darkening tail."""
    n = len(mix)
    t = time(seconds)
    for ch in range(2):
        impulse = filtered(t, 1150, 1120)*np.exp(-5.3*t/seconds)
        impulse[:round(.029*RATE)] = 0
        impulse *= wet / np.linalg.norm(impulse)
        for delay, gain in [(.049,.082),(.076,.060),(.133,.046),(.203,.032)]:
            impulse[int((delay+ch*.008)*RATE)] += gain
        mix[:,ch] += np.fft.irfft(np.fft.rfft(mix[:,ch]) * np.fft.rfft(impulse,n), n)


def theme():
    out = np.zeros((LENGTH, 2))
    # D minor pentatonic with occasional E and B-flat inflections.
    # Low strings, alternating open fifths and inversions.
    for bar, pair in enumerate([(38,45),(38,50),(34,41),(36,43),
                                (38,45),(41,48),(43,50),(33,40),
                                (34,41),(36,43),(38,45),(38,50),
                                (43,50),(34,41),(33,40),(38,45)]):
        for j, note in enumerate(pair):
            when = (bar*4 + j*1.50)*BEAT
            add(out, pluck(note+12, .29-.10*j), when, -.28+.30*j)
            t = time(7.7)
            phase = t*2*np.pi*hz(note)
            body = np.sin(phase)+.36*np.sin(2.003*phase)+.13*np.sin(3.008*phase)
            env = np.sin(np.pi*t/t[-1])**2
            add(out, body*env*(.086-.032*j), when-1.42, .16-.30*j)
    # Phrases separated by open spaces for the reed and the ambient bed.
    for beat, note, velocity, bend in [
        (0,62,.63,0),(1.5,65,.4,0),(2,67,.46,.014),(3.5,69,.65,0),
        (5.5,74,.49,0),(6,72,.45,0),(7,69,.54,0),(8,65,.47,.029),
        (10,62,.45,0),(12,60,.28,0),(13,55,.26,0),(15.5,57,.23,0),
        (16,62,.53,0),(18.5,69,.34,.014),(19,74,.56,0),
        (21,72,.31,0),(22,69,.43,0),(24,67,.49,.032),(26.5,62,.3,0),
        (27,65,.29,0),(28,64,.38,0),(30,57,.2,0),(31.5,62,.2,0),
        (32,65,.52,0),(33,69,.43,.031),(34,74,.57,0),(35.5,77,.44,0),
        (36,79,.45,0),(37.5,77,.3,0),(38,72,.41,0),(39,67,.36,0),
        (40,69,.49,.024),(42,65,.27,0),(43,62,.33,0),(45.5,57,.21,0),
        (48,67,.41,.026),(50,69,.43,0),(51.5,74,.31,0),
        (52,77,.43,0),(53.5,74,.21,0),(54,69,.28,0),(55,65,.29,0),
        (56,64,.36,0),(57.5,60,.26,0),(58,57,.32,0),
        (60,62,.49,0),(60.13,69,.30,0),(60.29,74,.29,0)
    ]:
        add(out, pluck(note,velocity,bend), beat*BEAT+RNG.uniform(-.015,.024),
            -.15 + .014*(note-65) + RNG.uniform(-.12,.12))
    for beat,note,span,lift in [(8.6,69,2.4,0),(10.7,67,1.8,.032),(12.3,64,3,.019),
                                 (20,65,3.8,-.028),(24.4,62,2.6,.02),(27,60,1.5,0),
                                 (28.2,57,3,.032),(40.5,74,3.2,0),(43.5,72,1.6,.018),
                                 (44.8,69,3.1,-.03),(49,70,2,-.01),(52,65,3,.021),
                                 (55.9,64,2.2,-.03),(58,62,4.4,.026)]:
        add(out, reed(note,span*BEAT,lift)*.148,beat*BEAT,.30)
    room(out,3.30,.31)
    t = np.arange(LENGTH)/RATE
    for ch in range(2):
        air = filtered(t,245,115)*.0038 + filtered(t,1070,590)*.00055
        out[:,ch] += air * (.86+.27*np.sin(2*np.pi*5*t/(LENGTH/RATE)+ch*.46))
        # Circular filtering preserves the seam, including trailing echoes.
        bins = np.fft.rfftfreq(LENGTH, 1/RATE)
        warmth = 1 / np.sqrt(1 + (bins/4750)**6)
        out[:,ch] = np.fft.irfft(np.fft.rfft(out[:,ch])*warmth,n=LENGTH)
    return out


def write(name, stereo, peak):
    stereo *= peak / np.max(np.abs(stereo))
    samples = np.rint(stereo*32767).astype('<i2')
    with wave.open(str(OUT/(name+'.wav')),'wb') as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(samples.tobytes())
    rms = 20*np.log10(np.std(stereo))
    print(f'{name} {len(stereo)/RATE:.2f}s  peak {20*np.log10(peak):.2f} dBFS  RMS {rms:.2f} dBFS')


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    write('reeds_at_dawn', theme(), .56)
    for name,length,notes,peak in [('menu_hover',.37,[(0,74)],.070),
                                   ('menu_confirm',.57,[(0,69),(.090,74)],.14)]:
        cue = np.zeros((round(length*RATE),2))
        for start,note in notes:
            add(cue,pluck(note,1,short=True),start,0.)
        room(cue,.27,.12)
        # Interface cues have no loop. Suppress any wrapped room tail at onset.
        cue *= np.minimum(1,np.arange(len(cue))/(.012*RATE))[:,None]
        cue *= np.minimum(1,np.arange(len(cue))[::-1]/(.075*RATE))[:,None]
        write(name,cue,peak)

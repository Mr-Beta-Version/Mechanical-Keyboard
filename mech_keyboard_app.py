"""
Mech Keyboard - system-wide mechanical keyboard sounds with a simple GUI.

Run from source:   python mech_keyboard_app.py
Build Windows exe: double-click build_exe.bat
"""

import sys
import threading

import numpy as np
import sounddevice as sd
from pynput import keyboard

SR = 44100
rng = np.random.default_rng()

# --------------------------------------------------------------------------
# Sound design
# Each preset layers: case resonance (modes) + bottom-out thud + switch click
# + metallic ping + a short room tail. Tweak numbers to taste.
# --------------------------------------------------------------------------
PRESETS = {
    "Cherry MX Blue (Clicky)": dict(
        modes=[(170, 55, .5), (340, 70, .3), (560, 90, .15)],
        thud=(900, 170, .7), delay_ms=5,
        click=(3500, 3000, 650, 1.0),
        ping=[(4300, 260, .5), (6700, 330, .3)], tail=.12, len=.16),
    "Cherry MX Brown (Tactile)": dict(
        modes=[(150, 45, .6), (300, 60, .3), (480, 80, .15)],
        thud=(800, 200, .8), delay_ms=4,
        click=(2600, 2200, 450, .55),
        ping=[(3000, 320, .2)], tail=.10, len=.16),
    "Cherry MX Red (Smooth)": dict(
        modes=[(130, 40, .7), (260, 55, .3)],
        thud=(700, 230, .8), delay_ms=0,
        click=(2200, 1800, 350, .3),
        ping=[], tail=.08, len=.15),
    "Topre Thock (Deep)": dict(
        modes=[(95, 32, .9), (190, 40, .5), (310, 55, .25)],
        thud=(450, 150, 1.0), delay_ms=0,
        click=(1500, 1200, 300, .2),
        ping=[], tail=.15, len=.20),
    "Holy Panda (Thocky Tactile)": dict(
        modes=[(110, 36, .9), (230, 48, .5), (400, 65, .3), (640, 85, .15)],
        thud=(600, 160, .9), delay_ms=3,
        click=(2000, 1600, 400, .45),
        ping=[(2400, 400, .15)], tail=.14, len=.20),
    "Creamy Marble (Premium Linear)": dict(
        modes=[(140, 34, .8), (280, 46, .45), (520, 60, .3), (880, 90, .2)],
        thud=(1100, 200, .8), delay_ms=0,
        click=(3000, 2500, 500, .3),
        ping=[(3600, 300, .2)], tail=.18, len=.22),
    "Vintage Typewriter": dict(
        modes=[(220, 28, .5), (440, 35, .4), (880, 45, .3), (1400, 60, .2)],
        thud=(1500, 120, .6), delay_ms=8,
        click=(5000, 4500, 500, 1.0),
        ping=[(5200, 180, .6), (7900, 220, .4)], tail=.25, len=.24),
}
DEFAULT_PRESET = "Holy Panda (Thocky Tactile)"


def _filter(x, lo=None, hi=None, order=3):
    """Zero-phase band filter using the FFT (no SciPy needed)."""
    X = np.fft.rfft(x)
    f = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 1e-9)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / f) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(X * g, len(x))


def _norm(x):
    return x / (np.max(np.abs(x)) + 1e-9)


def synth(P, pitch=1.0, len_mult=1.0, gain=1.0):
    """Render one stereo keystroke (float32, shape [n, 2])."""
    n = int(SR * P["len"] * len_mult)
    t = np.arange(n) / SR
    sig = np.zeros(n)

    # 1) case / plate resonance
    for f, d, a in P["modes"]:
        f = f * pitch * rng.uniform(0.98, 1.02)
        sig += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t * d)

    # 2) bottom-out thud (low-passed noise burst), optionally delayed
    lp, d, a = P["thud"]
    thud = _norm(_filter(rng.standard_normal(n), hi=lp * pitch) * np.exp(-t * d)) * a
    dn = int(SR * P["delay_ms"] / 1000)
    if dn:
        thud = np.concatenate([np.zeros(dn), thud[:n - dn]])
    sig += thud

    # 3) switch click (band-passed noise)
    c, bw, d, a = P["click"]
    lo = max(300, c * pitch - bw / 2)
    hi = c * pitch + bw / 2
    click = _filter(rng.standard_normal(n), lo=lo, hi=hi) * np.exp(-t * d)
    sig += _norm(click) * a * 0.9

    # 4) metallic ping / spring
    for f, d, a in P["ping"]:
        f = f * pitch * rng.uniform(0.97, 1.03)
        sig += a * 0.5 * np.sin(2 * np.pi * f * t) * np.exp(-t * d)

    # 5) short room tail (early reflections)
    tail = P["tail"]
    wet = np.zeros(n)
    for delay, amp in ((0.011, .5), (0.023, .32), (0.041, .2), (0.067, .12)):
        k = int(SR * delay)
        if k < n:
            wet[k:] += sig[:n - k] * amp
    sig = sig + _filter(wet, hi=5000) * tail * 2

    # fade-in avoids pops; soft-saturate for punch/loudness; normalize
    sig[:30] *= np.linspace(0, 1, 30)
    sig[-200:] *= np.linspace(1, 0, 200)
    sig = np.tanh(_norm(sig) * 2.2) / np.tanh(2.2)
    sig = _norm(sig) * 0.95 * gain

    # slight random stereo placement
    pan = rng.uniform(-0.25, 0.25)
    ang = (pan + 1) * np.pi / 4
    return np.stack([sig * np.cos(ang), sig * np.sin(ang)], axis=1).astype(np.float32)


class SoundBank:
    def __init__(self, preset, variants=8):
        P = PRESETS[preset]

        def bank(plo, phi, lm=1.0, g=1.0):
            return [synth(P, rng.uniform(plo, phi), lm, g) for _ in range(variants)]

        self.down = {
            "normal": bank(.94, 1.10),
            "space": bank(.62, .70, 1.35),
            "enter": bank(.74, .82, 1.15),
            "backspace": bank(.84, .92, 1.0),
            "modifier": bank(1.0, 1.12, .7, .8),
        }
        self.up = bank(1.45, 1.65, .4, .35)

    @staticmethod
    def classify(key):
        K = keyboard.Key
        if key == K.space:
            return "space"
        if key == K.enter:
            return "enter"
        if key in (K.backspace, K.delete):
            return "backspace"
        if key in (K.shift, K.shift_l, K.shift_r, K.ctrl, K.ctrl_l, K.ctrl_r,
                   K.alt, K.alt_l, K.alt_r, K.caps_lock, K.tab):
            return "modifier"
        return "normal"

    def pick_down(self, key):
        arr = self.down[self.classify(key)]
        return arr[rng.integers(len(arr))]

    def pick_up(self):
        return self.up[rng.integers(len(self.up))]


class Mixer:
    """Polyphonic stereo mixer with soft limiting."""

    def __init__(self):
        self.volume = 1.2  # 0.0 - 2.0
        self.voices = []
        self.lock = threading.Lock()
        self.stream = sd.OutputStream(
            samplerate=SR, channels=2, dtype="float32",
            blocksize=256, latency="low", callback=self._cb)

    def start(self):
        self.stream.start()

    def stop(self):
        self.stream.stop()
        self.stream.close()

    def play(self, buf):
        with self.lock:
            if len(self.voices) < 40:
                self.voices.append([buf, 0])

    def _cb(self, outdata, frames, time, status):
        out = np.zeros((frames, 2), dtype=np.float32)
        with self.lock:
            alive = []
            for v in self.voices:
                buf, pos = v
                chunk = buf[pos:pos + frames]
                out[:len(chunk)] += chunk
                v[1] += len(chunk)
                if v[1] < len(buf):
                    alive.append(v)
            self.voices = alive
        outdata[:] = np.tanh(out * self.volume * 1.3).astype(np.float32)


class Engine:
    def __init__(self, preset=DEFAULT_PRESET):
        self.enabled = True
        self.key_up_sound = True
        self.held = set()
        self.bank = SoundBank(preset)
        self.mixer = Mixer()
        self.listener = keyboard.Listener(on_press=self._press, on_release=self._release)

    def start(self):
        self.mixer.start()
        self.listener.start()

    def stop(self):
        self.listener.stop()
        self.mixer.stop()

    def set_preset(self, name):
        self.bank = SoundBank(name)  # atomic swap

    def _press(self, key):
        if key in self.held:
            return
        self.held.add(key)
        if self.enabled:
            self.mixer.play(self.bank.pick_down(key))

    def _release(self, key):
        self.held.discard(key)
        if self.enabled and self.key_up_sound:
            self.mixer.play(self.bank.pick_up())


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------
def run_gui():
    import tkinter as tk
    from tkinter import ttk

    engine = Engine()
    engine.start()

    root = tk.Tk()
    root.title("Mech Keyboard")
    root.geometry("440x430")
    root.configure(bg="#14161c")
    root.resizable(False, False)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TLabel", background="#14161c", foreground="#e8eaf0", font=("Segoe UI", 10))
    style.configure("H.TLabel", font=("Segoe UI", 16, "bold"))
    style.configure("TCheckbutton", background="#14161c", foreground="#e8eaf0", font=("Segoe UI", 10))
    style.configure("TScale", background="#14161c")
    style.configure("TCombobox", fieldbackground="#222634", background="#222634",
                    foreground="#e8eaf0")

    pad = dict(padx=22, anchor="w")
    ttk.Label(root, text="⌨  Mech Keyboard", style="H.TLabel").pack(pady=(18, 2), **pad)
    ttk.Label(root, text="Mechanical sounds for every keystroke, in any app").pack(pady=(0, 14), **pad)

    ttk.Label(root, text="Sound preset").pack(**pad)
    preset_var = tk.StringVar(value=DEFAULT_PRESET)
    combo = ttk.Combobox(root, textvariable=preset_var, values=list(PRESETS),
                         state="readonly", width=38)
    combo.pack(pady=(4, 14), **pad)
    combo.bind("<<ComboboxSelected>>", lambda e: engine.set_preset(preset_var.get()))

    vol_label = ttk.Label(root, text="Volume: 120%")
    vol_label.pack(**pad)

    def on_vol(v):
        engine.mixer.volume = float(v) / 100
        vol_label.config(text=f"Volume: {int(float(v))}%")

    vol = ttk.Scale(root, from_=0, to=200, value=120, length=380, command=on_vol)
    vol.pack(pady=(4, 14), **pad)

    en_var = tk.BooleanVar(value=True)
    up_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(root, text="Sound enabled", variable=en_var,
                    command=lambda: setattr(engine, "enabled", en_var.get())).pack(pady=2, **pad)
    ttk.Checkbutton(root, text="Key-release 'tick' sound", variable=up_var,
                    command=lambda: setattr(engine, "key_up_sound", up_var.get())).pack(pady=2, **pad)

    ttk.Label(root, text="Try typing here:").pack(pady=(14, 4), **pad)
    entry = tk.Text(root, height=4, width=46, bg="#222634", fg="#e8eaf0",
                    insertbackground="#e8eaf0", relief="flat", font=("Consolas", 11))
    entry.pack(padx=22)

    def on_close():
        engine.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


def run_cli():
    engine = Engine()
    engine.start()
    print("Running (CLI). Ctrl+C to quit.")
    try:
        engine.listener.join()
    except KeyboardInterrupt:
        pass
    engine.stop()


if __name__ == "__main__":
    run_cli() if "--cli" in sys.argv else run_gui()

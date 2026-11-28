# ⌨️ Mech Keyboard

Play satisfying **mechanical keyboard sounds** on every keystroke, in any app, system-wide. No audio files needed: all sounds are synthesized in real time.

## Features

- 🎹 **System-wide**: works in your browser, editor, games, chat apps, anywhere
- 🔊 **7 sound presets**: Cherry MX Blue, MX Brown, MX Red, Topre Thock, Holy Panda, Creamy Marble, Vintage Typewriter
- 🎚️ **Volume up to 200%** with soft limiting (loud without crackling)
- 🧠 **Natural variation**: every keystroke is slightly different, with stereo spread
- ⌨️ **Smart key sounds**: deeper sounds for Space, Enter and Backspace, lighter ones for Shift, Ctrl and Tab
- ⬆️ **Key-release "tick"** (optional)
- 🪟 **Simple GUI** with preset picker, volume slider, on/off toggle and a typing test box
- ⚡ **Low latency** and polyphonic, so fast typing overlaps cleanly

## Quick start (run from source)

Requires Python 3.9+.

```bash
git clone https://github.com/Mr-Beta-Version/mech-keyboard.git
cd mech-keyboard
pip install -r requirements.txt
python mech_keyboard_app.py
```

Run without the GUI:

```bash
python mech_keyboard_app.py --cli
```

## Build a Windows .exe

1. Install [Python 3.9+](https://www.python.org/downloads/) (tick **Add Python to PATH**).
2. Double-click `build_exe.bat`.
3. Your app will be at `dist/MechKeyboard.exe`.

## Platform notes

| Platform | Notes |
|----------|-------|
| **Windows** | Works out of the box. SmartScreen or antivirus may warn about the `.exe` because it listens to the keyboard. Choose *More info → Run anyway*. |
| **macOS** | Allow your Terminal or IDE in *System Settings → Privacy & Security → Accessibility* and *Input Monitoring*. |
| **Linux** | Works on X11. Wayland blocks global key listeners. |

## Presets

| Preset | Character |
|--------|-----------|
| Cherry MX Blue | Sharp, clicky |
| Cherry MX Brown | Soft tactile bump |
| Cherry MX Red | Smooth, quiet linear |
| Topre Thock | Deep, rounded |
| Holy Panda | Thocky with a tactile snap (default) |
| Creamy Marble | Premium, creamy linear pop |
| Vintage Typewriter | Bright, metallic clack |

### Make your own preset

Presets are plain dictionaries in `mech_keyboard_app.py`. Each sound layers:

- `modes`: case resonance as `(frequency, decay, amplitude)`
- `thud`: bottom-out thump as `(lowpass Hz, decay, amplitude)`
- `click`: switch click as `(center Hz, bandwidth, decay, amplitude)`
- `ping`: metallic ping as a list of `(frequency, decay, amplitude)`
- `tail`: room echo amount, `len`: sound length in seconds

Copy an existing preset, tweak the numbers, and it appears in the dropdown.

## Privacy

This app listens to key events **only to trigger a sound**. It does not record, store or transmit what you type, and it makes no network connections. Read the source to verify.

## Project structure

```
mech_keyboard_app.py   # main app (GUI + sound engine)
build_exe.bat          # builds the Windows executable
requirements.txt       # Python dependencies
```

## Tech

[numpy](https://numpy.org/) for sound synthesis, [sounddevice](https://python-sounddevice.readthedocs.io/) for low-latency audio output, [pynput](https://pynput.readthedocs.io/) for global key listening, and tkinter for the GUI.

## License

MIT. See `LICENSE`. Add a `LICENSE` file if you want others to be able to reuse the code.

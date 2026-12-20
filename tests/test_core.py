"""Pruebas sin hardware: simulamos teclas y bloques de audio con números.

Ejecutar:  python -m pytest
"""

import numpy as np
import pytest

from fmsoundpad import SAMPLE_RATE
from fmsoundpad.config import DEFAULT_PRESETS, _merge, DEFAULT_CONFIG, note_label
from fmsoundpad.dispatcher import Dispatcher
from fmsoundpad.mixer import Mixer
from fmsoundpad.voice import VoiceProcessor

BLOCK = 512


def ones(frames, value=0.1):
    return np.full((frames, 2), value, dtype=np.float32)


# ----------------------------------------------------------------- mezclador
def test_mixer_plays_and_finishes():
    m = Mixer()
    m.play("a", ones(700), gain=1.0)
    out = np.zeros((BLOCK, 2), np.float32)
    m.render(out)
    assert np.allclose(out, 0.1)
    out[:] = 0
    m.render(out)  # quedan 188 muestras
    assert np.allclose(out[:188], 0.1) and np.allclose(out[188:], 0)
    assert m.active_count == 0


def test_mixer_sums_and_toggle():
    m = Mixer()
    m.play("a", ones(5000))
    m.toggle("b", ones(5000))
    out = np.zeros((BLOCK, 2), np.float32)
    m.render(out)
    assert np.allclose(out, 0.2)  # dos sonidos se SUMAN
    m.toggle("b", ones(5000))  # segundo toque: lo apaga
    out[:] = 0
    m.render(out)
    assert np.allclose(out, 0.1)


def test_mixer_stop_all_and_voice_limit():
    m = Mixer(max_voices=3)
    for i in range(5):
        m.play(f"s{i}", ones(5000))
    out = np.zeros((BLOCK, 2), np.float32)
    m.render(out)
    assert m.active_count == 3
    m.stop_all()
    m.render(out)
    assert m.active_count == 0


# ---------------------------------------------------------------- dispatcher
class FakeSounds:
    def get(self, file):
        return ones(1000)


def make_dispatcher(keys):
    cfg = {"keys": keys}
    mixer = Mixer()
    voice = VoiceProcessor(DEFAULT_PRESETS)
    return Dispatcher(cfg, mixer, voice, FakeSounds()), mixer, voice


def render(mixer):
    out = np.zeros((BLOCK, 2), np.float32)
    mixer.render(out)
    return out


def test_key_plays_sound():
    d, mixer, _ = make_dispatcher({"60": {"action": "sound", "file": "x.wav"}})
    d.handle("note_on", 60, 100)
    render(mixer)
    assert mixer.active_count == 1


def test_hold_mode_stops_on_release_and_vel0():
    d, mixer, _ = make_dispatcher({"60": {"action": "sound", "file": "x.wav", "mode": "hold"}})
    d.handle("note_on", 60, 100)
    render(mixer)
    d.handle("note_on", 60, 0)  # velocidad 0 = soltar
    render(mixer)
    assert mixer.active_count == 0


def test_voice_actions():
    d, _, voice = make_dispatcher({
        "62": {"action": "voice", "preset": "ardilla"},
        "63": {"action": "mute"},
        "64": {"action": "pitch", "step": 2},
    })
    d.handle("note_on", 62)
    d.handle("note_on", 63)
    d.handle("note_on", 64)
    voice.apply_pending()
    assert voice.current == "ardilla"
    assert voice.muted
    assert voice.current_pitch() == 9  # 7 + 2


def test_learn_mode_captures_next_key_only():
    d, mixer, _ = make_dispatcher({"60": {"action": "sound", "file": "x.wav"}})
    got = []
    d.learn_callback = got.append
    d.handle("note_on", 60)
    render(mixer)
    assert got == [60] and mixer.active_count == 0  # aprender NO dispara el sonido
    assert d.learn_callback is None


def test_unknown_key_is_ignored():
    d, mixer, _ = make_dispatcher({})
    d.handle("note_on", 99)
    render(mixer)
    assert mixer.active_count == 0


# ---------------------------------------------------------------------- voz
@pytest.mark.parametrize("preset", list(DEFAULT_PRESETS))
def test_every_preset_keeps_block_size(preset):
    v = VoiceProcessor(DEFAULT_PRESETS)
    v.set_preset(preset)
    t = np.arange(BLOCK) / SAMPLE_RATE
    for _ in range(10):  # varios bloques seguidos, como en vivo
        out = v.process((0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32))
        assert out.shape == (BLOCK,) and out.dtype == np.float32
        assert np.all(np.isfinite(out))


def test_mute_gives_silence():
    v = VoiceProcessor(DEFAULT_PRESETS)
    v.toggle_mute()
    assert not np.any(v.process(np.ones(BLOCK, np.float32)))


# -------------------------------------------------------------------- config
def test_merge_keeps_new_defaults():
    merged = _merge(DEFAULT_CONFIG, {"audio": {"input": "Mi mic"}})
    assert merged["audio"]["input"] == "Mi mic"
    assert merged["audio"]["output"] == "CABLE Input"


def test_note_label():
    assert note_label(60) == "C4" and note_label(61) == "C#4"


# ------------------------------------------------------------ actualizaciones
def test_version_comparison_is_numeric_not_text():
    from fmsoundpad.system import is_newer
    assert is_newer("v0.10.0", "0.9.0")  # como texto, "0.10" < "0.9" (¡error clásico!)
    assert is_newer("v0.1.12", "0.1.9")
    assert not is_newer("v0.1.5", "0.1.5")
    assert not is_newer("v0.1.4", "0.1.5")


# ------------------------------------------------------------- puerto MIDI
from fmsoundpad.engine import pick_midi_port


def test_pick_port_by_firmware_name():
    assert pick_midi_port(["Microsoft GS Wavetable Synth", "Felucca 1"]) == "Felucca 1"
    assert pick_midi_port(["FM-1 0"]) == "FM-1 0"


def test_pick_port_user_choice_wins_and_old_default_falls_back():
    ports = ["Felucca 1", "Akai MPK 2"]
    assert pick_midi_port(ports, "akai") == "Akai MPK 2"
    assert pick_midi_port(ports, "FM-1") == "Felucca 1"  # config vieja: igual lo encuentra


def test_pick_single_unknown_keyboard_but_not_ambiguous():
    assert pick_midi_port(["Microsoft GS Wavetable Synth", "Raro 3"]) == "Raro 3"
    assert pick_midi_port(["Raro 3", "Otro 4"]) is None


# --------------------------------------------------------------- monitoreo
from fmsoundpad.monitor import RingBuffer


def test_ring_buffer_wraps_around_and_keeps_order():
    rb = RingBuffer(capacity=10, channels=1, max_latency=100)
    out = np.zeros((4, 1), np.float32)
    for start in range(0, 40, 4):  # escribir y leer varias vueltas
        block = np.arange(start, start + 4, dtype=np.float32).reshape(-1, 1)
        rb.write(block)
        assert rb.read(out) == 4
        assert np.array_equal(out[:, 0], block[:, 0])


def test_ring_buffer_underrun_gives_silence():
    rb = RingBuffer(capacity=16, channels=1)
    rb.write(np.ones((2, 1), np.float32))
    out = np.full((5, 1), 9, np.float32)
    assert rb.read(out) == 2
    assert np.array_equal(out[:, 0], [1, 1, 0, 0, 0])


def test_ring_buffer_drops_old_audio_to_limit_latency():
    rb = RingBuffer(capacity=1000, channels=1, max_latency=8)
    rb.write(np.arange(20, dtype=np.float32).reshape(-1, 1))  # 20 pendientes > 8
    out = np.zeros((2, 1), np.float32)
    rb.read(out)
    assert out[0, 0] == 16  # saltó a lo más reciente (20 - 8/2)
    assert rb.available <= 8


def test_engine_sends_same_mix_to_obs_and_headphones():
    import copy
    from fmsoundpad.config import DEFAULT_CONFIG
    from fmsoundpad.engine import Engine

    cfg = copy.deepcopy(DEFAULT_CONFIG)
    cfg["monitor"].update(enabled=True, volume=0.5)
    e = Engine(cfg)
    e.monitor.enabled = True
    e.monitor._stream = object()  # simulamos que los audífonos están abiertos
    mic = np.full((BLOCK, 1), 0.2, np.float32)
    to_obs = np.zeros((BLOCK, 2), np.float32)
    e._callback(mic, to_obs, BLOCK, None, None)
    to_phones = np.zeros((BLOCK, 2), np.float32)
    e.monitor._callback(to_phones, BLOCK, None, None)
    assert np.allclose(to_obs, 0.2)
    assert np.allclose(to_phones, to_obs * 0.5)  # misma mezcla, con su propio volumen


def test_monitor_shows_note_names():
    import copy
    from types import SimpleNamespace
    from fmsoundpad.config import DEFAULT_CONFIG
    from fmsoundpad.engine import Engine

    e = Engine(copy.deepcopy(DEFAULT_CONFIG))
    e._on_midi(SimpleNamespace(type="note_on", note=49, velocity=90))
    assert "49" in e.midi_log[-1] and "C#3" in e.midi_log[-1]

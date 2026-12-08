"""Speak a line: say.py VOICE OUT.wav "text". Voices: piper:NAME or kokoro:NAME."""
import sys
import wave

voice, out, text = sys.argv[1:4]
engine, name = voice.split(":")
if engine == "piper":
    from piper import PiperVoice
    with wave.open(out, "wb") as f:
        PiperVoice.load(f"/voices/{name}.onnx").synthesize_wav(text, f)
else:
    import soundfile
    from kokoro_onnx import Kokoro
    samples, rate = Kokoro("/voices/kokoro-v1.0.onnx", "/voices/voices-v1.0.bin").create(
        text, voice=name, speed=1.0, lang="en-gb" if name.startswith("b") else "en-us")
    soundfile.write(out, samples, rate)

# Text to speech for the stream: Piper and Kokoro, with only voices we may use commercially.
FROM python:3.12-slim
RUN pip install --no-cache-dir piper-tts kokoro-onnx soundfile
WORKDIR /voices
RUN python -c "import urllib.request as u; \
base='https://huggingface.co/rhasspy/piper-voices/resolve/main/en/'; \
[u.urlretrieve(base+p+e, p.split('/')[-1]+e) for p in ('en_GB/northern_english_male/medium/en_GB-northern_english_male-medium','en_US/joe/medium/en_US-joe-medium') for e in ('.onnx','.onnx.json')]; \
k='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'; \
[u.urlretrieve(k+f, f) for f in ('kokoro-v1.0.onnx','voices-v1.0.bin')]"
COPY say.py /say.py
ENTRYPOINT ["python", "/say.py"]

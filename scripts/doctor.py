import importlib.util, platform
print('Platform:', platform.platform())
for m in ['PySide6','sounddevice','faster_whisper','numpy']:
    print(f'{m}:', 'installed' if importlib.util.find_spec(m) else 'MISSING')
print('Silero VAD:', 'installed' if importlib.util.find_spec('silero_vad') else 'optional/missing')

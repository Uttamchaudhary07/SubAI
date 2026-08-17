from __future__ import annotations
import sys
import sounddevice as sd

if sys.platform != 'darwin':
    raise SystemExit('This diagnostic is for macOS only.')

devices = []
for i, d in enumerate(sd.query_devices()):
    if d['max_input_channels'] or d['max_output_channels']:
        devices.append((i, d))

print('Subtitle AI macOS audio check')
print('--------------------------------')
for i, d in devices:
    print(f"[{i}] {d['name']} | in={int(d['max_input_channels'])} out={int(d['max_output_channels'])} rate={d['default_samplerate']}")

blackhole = next(((i,d) for i,d in devices if 'blackhole' in d['name'].lower() and d['max_input_channels']), None)
outputs = [d for _, d in devices if d['max_output_channels']]
multi = next((d for d in outputs if 'multi-output' in d['name'].lower()), None)

print()
if blackhole:
    print(f"✓ BlackHole capture input found: [{blackhole[0]}] {blackhole[1]['name']}")
else:
    print('✗ No BlackHole input found.')

if multi:
    print(f"✓ Multi-Output Device visible: {multi['name']}")
else:
    print('! Multi-Output Device is not visible to PortAudio.')

print('\nRequired routing:')
print('  macOS Sound Output -> Multi-Output Device')
print('  Multi-Output members -> your speakers/headphones + BlackHole 2ch')
print('  Subtitle AI Audio source -> BlackHole 2ch')
print('\nIf the app meter remains at zero while video plays, the issue is routing into BlackHole, not Whisper/VAD.')

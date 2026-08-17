from subtitle_ai.audio.devices import list_devices
for d in list_devices():
    print(f"[{d.index}] {d.name} | {d.hostapi} | in={d.max_input_channels} out={d.max_output_channels}")

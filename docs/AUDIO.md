# Audio capture

## macOS
macOS does not generally expose another app's playback stream as a normal microphone input. The reliable deployment pattern is to route playback to a CoreAudio loopback/virtual output (for example BlackHole), then select that device in Subtitle AI. The capture layer itself remains independent of the model pipeline.

## Windows
The source uses PortAudio and enables `sounddevice.WasapiSettings(loopback=True)` when the selected device is backed by WASAPI. Select the output device whose playback should become subtitle input.

## Other systems
Select a PulseAudio/PipeWire/PortAudio monitor or loopback device when the OS exposes one.

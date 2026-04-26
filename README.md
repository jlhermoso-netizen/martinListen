# Martin Listener

Offline Spanish wake-word listener that continuously monitors the microphone for commands around the keyword `martin` / `martín` and forwards recognized commands to `http://localhost:8080/api/home/commands`.

## Dependencies

The runtime is intentionally local-first:

- `sounddevice`: microphone capture
- `webrtcvad`: speech activity detection to reduce background-noise impact
- `faster-whisper` + `numpy`: offline Spanish transcription
- `setuptools`: provides `pkg_resources`, required by `webrtcvad`
- Python standard library `urllib`: local HTTP delivery

## Running

1. Install the package and runtime dependencies in your virtual environment.
2. Start the listener:

```bash
python3 -m martin_listener
```

Useful environment variables:

- `MARTIN_SAMPLE_RATE` (default `16000`)
- `MARTIN_PRE_BUFFER_SECONDS` (default `10`)
- `MARTIN_POST_WAKE_SECONDS` (default `10`)
- `MARTIN_SILENCE_TIMEOUT_MS` (default `1200`)
- `MARTIN_MODEL_SIZE` (default `tiny`)
- `MARTIN_MODEL_PATH` (optional local model directory; overrides `MARTIN_MODEL_SIZE`)
- `MARTIN_LOCAL_FILES_ONLY` (default `true`; prevents model downloads)
- `MARTIN_ENERGY_THRESHOLD` (default `450`; fallback detector sensitivity if `webrtcvad` is unavailable)
- `MARTIN_MICROPHONE_QUEUE_FRAMES` (default `1024`; queue depth before audio frames are dropped)
- `MARTIN_API_URL` (default `http://localhost:8080/api/home/commands`)

The listener prints console logs for buffer state, speech activity, transcript decisions, wake-word matches, and HTTP delivery outcomes.

## Common startup fixes

If startup fails with `No module named 'pkg_resources'`, install or refresh the runtime dependencies in the active virtual environment:

```bash
pip install -e .
```

If `webrtcvad` still cannot load, the listener now falls back to a local amplitude-based detector and logs that decision at startup. You can tune its sensitivity with `MARTIN_ENERGY_THRESHOLD`.

For real-time behavior on modest hardware, the default model is now `tiny`, partial transcriptions run in the background, and the microphone queue is deeper to absorb temporary ASR spikes.

If you want strict local-only execution, keep the default `MARTIN_LOCAL_FILES_ONLY=true` and point to a model already available on disk:

```bash
MARTIN_MODEL_PATH=/ruta/a/un/modelo/local PYTHONPATH=src python3 -m martin_listener
```

If you do not have a local model yet, allow a one-time download and then return to local-only mode:

```bash
MARTIN_LOCAL_FILES_ONLY=false PYTHONPATH=src python3 -m martin_listener
```

## Why

The project needs a privacy-preserving voice interface that can listen continuously for Spanish commands without relying on cloud services. The listener must tolerate accents, background noise, and variable keyword placement around the command so users can naturally invoke "martin" before or after the spoken instruction.

## What Changes

- Add an always-on local listener designed for Spanish speech recognition and wake-word handling around the keyword "martin".
- Capture a rolling pre-buffer of roughly 10 seconds before keyword detection and continue recording after detection until either a pause is detected or 10 additional seconds elapse.
- Normalize recognized text so the forwarded command excludes the wake word and is resilient to common accent and casing variations such as "martin" and "martín".
- Emit console logs that include buffered audio/debug context to help diagnose wake-word detection, transcription quality, and noisy environments.
- Forward each detected command to `POST http://localhost:8080/api/home/commands` with body `{ "command": "<orden>" }`.

## Capabilities

### New Capabilities
- `wake-word-command-capture`: Continuous local listening, wake-word detection, buffered capture, Spanish transcription, and debug logging for commands around "martin".
- `command-http-forwarding`: Delivery of recognized commands to the local home API after the wake word has been removed from the command text.

### Modified Capabilities

## Impact

- Adds an offline audio pipeline, speech recognition stack, wake-word matching, and noise-tolerant preprocessing in the local application.
- Introduces integration with the local HTTP endpoint at `http://localhost:8080/api/home/commands`.
- Requires code and configuration for buffering, pause detection, logging, and Spanish-language command normalization.

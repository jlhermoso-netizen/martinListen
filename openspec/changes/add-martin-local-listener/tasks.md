## 1. Listener foundation

- [x] 1.1 Create the Python module structure and configuration surface for the offline listener service.
- [x] 1.2 Add and document the local audio, VAD, transcription, and HTTP dependencies required by the listener.

## 2. Audio capture and wake-word pipeline

- [x] 2.1 Implement microphone capture with a rolling 10-second in-memory audio buffer.
- [x] 2.2 Implement speech-segment detection and capture-session management that preserves pre-buffer audio and closes on pause or 10-second timeout.
- [x] 2.3 Implement Spanish transcription plus normalized wake-word matching that accepts "martin" and "martín".

## 3. Command extraction and delivery

- [x] 3.1 Extract the user command from the transcript while removing the wake word when it appears before or after the instruction.
- [x] 3.2 Send recognized commands to `POST http://localhost:8080/api/home/commands` with the required JSON payload and explicit failure logging.

## 4. Observability and verification

- [x] 4.1 Add console logging for buffer state, speech activity, wake-word detection, transcript decisions, and HTTP delivery outcomes.
- [x] 4.2 Add automated verification for buffered capture, wake-word stripping, and request payload generation.

## Context

The change introduces a new local-first voice input pipeline for Spanish-speaking users. The application must listen continuously in the background, detect the wake word "martin" even when spoken with accent variation, recover up to 10 seconds of speech before detection, continue capturing after detection, and forward the final command to a local HTTP API without relying on any cloud service.

The current project has no prior speech-processing specs, so this design establishes the initial architecture. The strongest constraints are privacy, Spanish transcription quality, tolerance to environmental noise, and debuggability through console logs that expose buffer and recognition state.

## Goals / Non-Goals

**Goals:**
- Build a fully offline audio pipeline in Python for continuous listening and Spanish command transcription.
- Capture command audio when the wake word appears before or after the spoken instruction by combining a rolling pre-buffer with post-detection capture.
- Normalize transcribed text so wake-word variants do not leak into the outgoing command.
- Log enough runtime state to debug false activations, missed captures, silence detection, and outbound request failures.
- Send detected commands to `POST http://localhost:8080/api/home/commands`.

**Non-Goals:**
- Defining the downstream behavior of the home automation API after it receives a command.
- Supporting languages other than Spanish in the first iteration.
- Providing a GUI, persistent audio storage, or remote telemetry.
- Guaranteeing studio-grade recognition in extreme noise; the design targets robust household conditions with clear mitigation paths.

## Decisions

### 1. Python offline pipeline with modular stages
Use Python as the primary runtime because the project explicitly prefers it and the offline speech ecosystem is strongest there. Structure the listener as modular stages:
1. microphone capture into a rolling PCM ring buffer,
2. voice activity detection (VAD) to identify speech segments and silence boundaries,
3. low-latency Spanish transcription for candidate speech,
4. keyword matching and capture window management,
5. final transcription cleanup and HTTP delivery.

**Why this approach:** it keeps the wake-word and transcription logic inspectable and debuggable, and it avoids tying the system to a single opaque engine.

**Alternatives considered:** a dedicated wake-word engine plus a separate ASR model was rejected for the initial design because the wake word may appear either before or after the command, so text-level matching over buffered Spanish speech better fits the requirement.

### 2. Rolling 10-second pre-buffer plus bounded post-buffer
Maintain a continuous in-memory ring buffer with the most recent 10 seconds of audio. When a transcript chunk contains the wake word, promote the buffered audio into an active capture session and keep collecting audio until either:
- VAD detects a terminal pause after speech, or
- 10 additional seconds have elapsed since wake-word detection.

**Why this approach:** it satisfies both supported utterance shapes:
- "martin enciende la luz"
- "enciende la luz martin"

The pre-buffer recovers the speech that occurred before keyword detection, while the bounded post-buffer prevents runaway captures.

**Alternatives considered:** storing only post-trigger audio fails the "keyword after command" case; storing unlimited audio increases ambiguity and memory usage.

### 3. Spanish-first transcription with normalization and fuzzy wake-word matching
Use an offline Spanish-capable ASR model such as Faster-Whisper configured for Spanish transcription. Normalize recognized text by lowercasing, stripping punctuation, and removing diacritics before wake-word matching so "martin" and "martín" resolve to the same token. Keep the original transcript available for logs, but derive the outgoing command from the normalized token boundaries to remove the wake word cleanly.

**Why this approach:** Spanish ASR quality matters more than exact phoneme spotting, and normalization is the simplest way to reduce accent-related misses without internet dependence.

**Alternatives considered:** exact string matching is too brittle; phonetic matching alone is harder to validate and debug than normalized token matching backed by ASR output.

### 4. Noise resilience through preprocessing and VAD gating
Run capture in mono at a fixed sample rate suitable for the ASR model. Apply VAD before transcription so the recognizer processes speech-heavy chunks instead of raw continuous audio. Expose thresholds for speech probability, minimum speech duration, and end-of-speech silence in configuration so tuning can happen without redesign.

**Why this approach:** VAD reduces background noise impact, lowers compute cost, and gives a clear pause signal for ending captures.

**Alternatives considered:** transcribing the entire stream continuously would be simpler but more expensive and noisier in practice.

### 5. Console-first structured debugging
Emit console logs for:
- ring buffer fill and rollover state,
- VAD speech start/stop events,
- partial transcripts considered for wake-word matching,
- wake-word detections and normalized matches,
- final command extraction,
- outbound HTTP request success or failure.

Logs should expose buffer timing and transcript snippets rather than raw audio bytes so operators can understand what happened without persisting sensitive recordings.

**Why this approach:** it meets the debugging requirement while keeping privacy aligned with the local-only design.

## Risks / Trade-offs

- **[ASR latency on modest hardware]** → Mitigation: use a smaller Spanish-capable offline model by default and keep model size configurable.
- **[False positives or missed wake-word detections in noisy rooms]** → Mitigation: normalize text, gate transcription with VAD, and expose thresholds plus keyword variants for tuning.
- **[Command boundary mistakes when the keyword appears mid-utterance]** → Mitigation: extract command text by removing only wake-word tokens and trimming adjacent filler/punctuation, then log the before/after transcript.
- **[Sensitive spoken content appearing in logs]** → Mitigation: log short transcript snippets and timing metadata only, with the option to redact or reduce verbosity in production.
- **[Local API unavailable]** → Mitigation: surface failures explicitly in console logs and do not silently drop the error condition.

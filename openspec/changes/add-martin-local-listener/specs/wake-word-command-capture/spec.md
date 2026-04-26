## ADDED Requirements

### Requirement: Listener operates fully offline for Spanish command capture
The system SHALL capture microphone audio, detect candidate commands, and transcribe Spanish speech without requiring any internet connection or remote service.

#### Scenario: Offline startup
- **WHEN** the listener starts in an environment without internet access
- **THEN** it begins monitoring the microphone locally
- **AND** it does not require a cloud dependency to process Spanish speech

### Requirement: Listener maintains a rolling pre-buffer around the wake word
The system SHALL keep the most recent 10 seconds of microphone audio in memory so a command spoken before the wake word can still be included in the final capture.

#### Scenario: Wake word spoken after the command
- **WHEN** the user says "enciende la luz martin"
- **THEN** the final captured audio includes the earlier command phrase from the rolling buffer

### Requirement: Listener continues capture after wake-word detection until a pause or timeout
After the wake word is detected, the system SHALL continue capturing speech until either a pause is detected or 10 seconds have elapsed since detection, whichever happens first.

#### Scenario: Wake word spoken before the command
- **WHEN** the user says "martin enciende la luz"
- **THEN** the listener keeps recording after wake-word detection
- **AND** it closes the capture when speech ends or the 10-second post-detection limit is reached

### Requirement: Wake-word matching tolerates accent variation
The system SHALL treat accent and casing variants of the wake word as equivalent during detection so "martin" and "martín" activate the same capture behavior.

#### Scenario: Accented wake word
- **WHEN** the transcript contains "martín"
- **THEN** the listener treats it as a valid wake-word match

### Requirement: Listener logs buffer and recognition state for debugging
The system SHALL emit console logs that describe buffer timing, speech activity, wake-word detection, and transcript processing for each candidate command.

#### Scenario: Candidate command processed
- **WHEN** the listener evaluates a speech segment that may contain the wake word
- **THEN** the console output includes enough buffer and transcript context to explain whether the segment was accepted or rejected

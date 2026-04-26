## ADDED Requirements

### Requirement: Forward detected commands to the local home API
When the listener extracts a valid command associated with the wake word, the system SHALL send an HTTP `POST` request to `http://localhost:8080/api/home/commands` with JSON body `{ "command": "<orden del usuario>" }`.

#### Scenario: Command ready for delivery
- **WHEN** the listener finalizes the command text "enciende la luz"
- **THEN** it sends `POST http://localhost:8080/api/home/commands`
- **AND** the JSON body contains `"command": "enciende la luz"`

### Requirement: Wake word is removed from the delivered command
The system SHALL exclude the wake word from the command text before sending the HTTP request, regardless of whether the wake word was spoken before or after the command.

#### Scenario: Wake word before command
- **WHEN** the transcript is "martin enciende la luz"
- **THEN** the delivered command is "enciende la luz"

#### Scenario: Wake word after command
- **WHEN** the transcript is "enciende la luz martin"
- **THEN** the delivered command is "enciende la luz"

### Requirement: Delivery failures are surfaced in logs
If the local HTTP request cannot be completed or returns an error, the system SHALL log the failure explicitly for debugging and operations.

#### Scenario: Local API unavailable
- **WHEN** the listener attempts to send a command while `http://localhost:8080/api/home/commands` is unavailable
- **THEN** the console output records the request failure

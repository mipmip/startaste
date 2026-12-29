# Spec Delta

## MODIFIED Requirements

### Requirement: Tests never reach the network
Tests SHALL mock external services at the HTTP layer and SHALL make no real network requests except to the packaged Startaste service over loopback inside the isolated NixOS test VM.

#### Scenario: Running the suite offline
- **WHEN** the suite runs without external network access
- **THEN** every test still passes

#### Scenario: An unmocked request
- **WHEN** code under test would make an unmocked request outside the VM loopback exception
- **THEN** the test fails before reaching the network

## ADDED Requirements

### Requirement: End-to-end MCP verification
The NixOS module check SHALL exercise the packaged service over Streamable HTTP from a separate client using isolated SQLite fixtures and test credentials.

#### Scenario: Authenticated session
- **WHEN** a client initializes with a valid token and lists tools
- **THEN** it sees exactly the seven documented tools with descriptions
- **AND** overview and both source searches in that session return the expected counts and matching fixture identities
- **AND** the stored records remain unchanged

#### Scenario: Authentication boundaries
- **WHEN** the client probes health without credentials and attempts MCP access with missing and invalid tokens
- **THEN** health returns 200 and only liveness information
- **AND** both MCP attempts return identical 401 responses without a WWW-Authenticate challenge

#### Scenario: Failed exchange
- **WHEN** initialization or a required call times out, returns an error or yields unexpected data
- **THEN** the module check fails even if authentication succeeded

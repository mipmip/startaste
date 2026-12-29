# Proposal

## Why

Startaste imports FastMCP, which the Python MCP SDK shipped with NixOS 26.11 no longer provides. The current VM probe accepts any response except 401, including server errors.

## What Changes

- **BREAKING** for source installations using SDK 1.x. Require SDK 2.x and align the development shell and packaged server.
- Preserve the seven tools, authentication, proxy checks and read-only access.
- Exercise the packaged service with an authenticated SDK client and known database records in the NixOS VM.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `testing` gains an offline, end-to-end MCP check with a narrow exception for VM-local loopback traffic.

## Impact

Affects the Python server adapter, dependency pins, direct tool tests and NixOS module check. Existing client configuration, CLI flags, NixOS options and stored data stay compatible.

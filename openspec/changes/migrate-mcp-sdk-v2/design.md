# Design

## Context

The flake overlay consumes the caller's Python packages. The dev shell reads requirements.txt. Direct pytest calls bypass HTTP and the existing VM only probes authorization.

## Goals / Non-Goals

**Goals** Keep one SDK 2.x adapter and verify the installed CLI under systemd with real SQLite data.

**Non-Goals** No v1 fallback, OAuth changes, new tools, schema migration or change to the user's NixOS channel.

## Decisions

- Target the inspected 2.3.0 API. Align the flake lock and requirements while retaining the overlay's package source. A private v1 pin would leave downstream 26.11 builds on the obsolete adapter.
- Construct MCPServer from mcp.server with the existing instructions and decorators. Pass explicit transport security to streamable_http_app(). Keep its Starlette lifespan, scoped middleware and health route. Implicit loopback defaults would reject declared proxy hosts.
- Assert successful CallToolResult payloads in direct tests. Retain the authentication, Host, Origin and read-only regression cases.
- Extend the existing NixOS VM check instead of opening sockets in pytest. Seed a known star and HN item in the initialized VM database before restarting the unit. Run a separate SDK client inside the guest against 127.0.0.1:8766/mcp. Initialize once, enumerate tools and verify overview and searches in that session. Compare stored records after closing the client.

## Risks / Trade-offs

- VM startup cost → keep fast direct tests and reuse the running guest.
- Hung client or misleading HTTP success → bound client execution, fail on protocol errors and compare actual values.
- Dependency drift → verify the resolved SDK in both builds and exercise the 26.11 overlay.

## Migration Plan

Ship the pins and adapter together after pytest and the VM check pass. Restart the service with existing tokens and database. Roll back to the prior package with its matching SDK if needed.

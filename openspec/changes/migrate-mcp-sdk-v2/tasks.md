# Tasks

## 1. SDK and server

- [x] 1.1 Pin mcp 2.3.0 in requirements.txt and update the nixpkgs lock to a compatible 2.x package. Verify the SDK version and MCPServer import in the dev shell and the package dependency graph.
- [x] 1.2 Migrate startaste/mcp/server.py to MCPServer, passing transport security at HTTP app creation. Verify health, scoped bearer rejection, discovery 404, allowed Host and Origin, and rejected hosts in tests/test_mcp_server.py.
- [x] 1.3 Update direct tool tests for successful SDK 2.x result objects. Run the MCP and read-only database tests and confirm all seven tools retain their names, descriptions and payloads.
- [x] 1.4 Record the SDK requirement in CHANGELOG.md and check that README client examples still match the CLI.

## 2. NixOS end-to-end coverage

- [x] 2.1 Extend nix/tests/module.nix with an isolated SDK client and deterministic GitHub and HN rows. Verify fixture counts before starting the session and limit requests to guest loopback.
- [x] 2.2 Assert public health and identical missing/invalid token responses including absence of a challenge. Verify an unauthenticated request cannot initialize.
- [x] 2.3 Replace the non-401 success probe with bounded authenticated initialization, exact tool discovery, overview, search_stars and search_upvotes in one session. Assert fixture values, clean session closure and unchanged database rows. Verify a wrong expected value fails the check.
- [x] 2.4 Document the VM check in README.md and run the documented command to confirm it exercises the packaged service.

## 3. Integration

- [x] 3.1 Run nix develop -c pytest tests/ and nix flake check -L on a VM-capable Linux builder. Verify both suites pass without external services.
- [x] 3.2 Build the overlay against NixOS 26.11 and run the module check with that package. Record the resolved SDK version and successful end-to-end exchange.

## Verification

On x86_64-linux, all 153 pytest cases passed. The VM initialized an authenticated
session, discovered all seven tools and verified both sources with SDK 2.3.0
on the locked nixpkgs and NixOS 26.11 (c0e0185d28c3). A separate VM run
expecting the wrong HN id failed on the returned id 10 as intended.

# shared-core-for-web-and-mcp

## Context

Independent Web and MCP clients need identical Sudoku semantics.

## Decision

Place validation and verification in sudoku_core.py and reuse the existing engines.

## Alternatives

A second solver or a loopback HTTP dependency would duplicate logic or require another service.

## Consequences

Both adapters can evolve their transport contracts independently.

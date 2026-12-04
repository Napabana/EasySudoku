# local-stdio-mcp

## Context

Agent users need an installable tool without operating a website.

## Decision

Use the official Python SDK over STDIO with a console entry point.

## Alternatives

HTTP hosting would add deployment and authentication requirements.

## Consequences

Basic installation needs neither OCR weights nor FastAPI.

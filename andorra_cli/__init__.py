"""Andorra CLI — a unified, agent-first assistant for the Principality of Andorra.

Exposes Andorra's dispersed public data and services (news, transport, weather,
BOPA, procedures, places) through a clean, cached, security-hardened core that
any agent can consume over MCP, or a human over the CLI.

Design principles:
  * stdlib-only core (zero heavy deps) -> portable, auditable, small attack surface
  * read tools are safe by default; write/action tools are gated and audited
  * every outbound request is domain-allowlisted, rate-limited and cached
"""

__version__ = "0.1.0"
__all__ = ["__version__"]

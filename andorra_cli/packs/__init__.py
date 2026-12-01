"""Domain packs — one module per slice of Andorran life.

Each pack is independent and exposes plain functions that return normalized
:mod:`andorra_cli.core.models` objects. Network access always goes through an
injected client (default: :data:`andorra_cli.core.http.default_client`) so every
pack is fully testable offline.
"""

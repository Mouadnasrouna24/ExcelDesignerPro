"""Ownership model conventions (Phase 1 structure only).

Every business table (records, activity_log, custom_templates, settings, counters, etc.)
MUST include a non-null `user_id` foreign key to the users table.

All queries MUST be scoped by the authenticated current user, e.g.:
    SELECT ... WHERE user_id = :current_user_id

No endpoint may accept a client-supplied user_id for ownership.
This is required for strict per-user data isolation.
"""

# Phase 2+: SQLAlchemy mixins/models will be implemented here.

"""Local resource policy written for this product, independent of cloud billing.

Text bounds protect model context and process memory. These are per-request
resource controls, never subscription allowances or monthly quotas.
"""
import os

def positive_env(name, default):
    value = int(os.environ.get(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value

THUMBNAIL_MAX_SOURCE_MINUTES = 0
THUMBNAIL_TITLE_MAX_CHARS = positive_env("TITLE_MAX_CHARS", 1000)
THUMBNAIL_MESSAGE_MAX_CHARS = positive_env("MESSAGE_MAX_CHARS", 32000)
DESCRIBE_TRANSCRIPT_MAX_CHARS = positive_env("TRANSCRIPT_MAX_CHARS", 100000)
THUMBNAIL_CONVERSATION_MAX_TURNS = positive_env("CONVERSATION_MAX_TURNS", 100)
THUMBNAIL_REFINES_PER_SESSION = 2**63 - 1
SAAS_MAX_SCRIPTS = positive_env("MAX_SCRIPTS_PER_REQUEST", 20)
SAAS_DESCRIPTION_MAX_CHARS = positive_env("DESCRIPTION_MAX_CHARS", 32000)

"""Smoke-check Meta env vars and print OAuth URL (secret never printed)."""

import os
import sys
from pathlib import Path

import django

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings  # noqa: E402

from social.services.meta import build_oauth_url  # noqa: E402


def main() -> None:
    required = [
        "META_APP_ID",
        "META_APP_SECRET",
        "META_REDIRECT_URI",
        "META_GRAPH_VERSION",
    ]
    missing = [key for key in required if not getattr(settings, key, None)]
    if missing:
        print("FAIL: missing settings:", ", ".join(missing))
        sys.exit(1)

    print("OK: Meta env loaded")
    print(f"  META_APP_ID={settings.META_APP_ID}")
    print(f"  META_REDIRECT_URI={settings.META_REDIRECT_URI}")
    print(f"  META_GRAPH_VERSION={settings.META_GRAPH_VERSION}")
    print(f"  META_APP_SECRET set={'yes' if settings.META_APP_SECRET else 'no'}")
    print("OAuth URL:")
    print(build_oauth_url())


if __name__ == "__main__":
    main()

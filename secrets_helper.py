"""Load md2pdf configuration from environment, macOS Keychain, and .env fallback.

Lookup priority for each secret key:
  1. Existing process environment variable
  2. macOS Keychain (services: md2pdf:<KEY>, then apikey:<KEY>)
  3. ~/.config/md2pdf/.env (legacy fallback and non-secret preferences)
"""
import getpass
import os
import subprocess
from pathlib import Path

DEFAULT_ENV_PATH = Path.home() / ".config" / "md2pdf" / ".env"
DEFAULT_SECURITY_BIN = "/usr/bin/security"
DEFAULT_PREFIXES = ("md2pdf", "apikey")


class SecretStore:
    """Reads secrets from macOS Keychain with .env fallback."""

    def __init__(self, env_path=None, security_bin=None, prefixes=None, account=None):
        self.env_path = Path(env_path) if env_path is not None else DEFAULT_ENV_PATH
        if security_bin is None:
            security_bin = os.environ.get("MD2PDF_SECURITY_BIN", DEFAULT_SECURITY_BIN)
        self.security_bin = security_bin
        if prefixes is None:
            env_prefixes = os.environ.get("MD2PDF_KEYCHAIN_PREFIXES")
            prefixes = tuple(env_prefixes.split()) if env_prefixes else DEFAULT_PREFIXES
        self.prefixes = tuple(prefixes)
        self.account = account or os.environ.get("USER") or getpass.getuser()

    def get_from_keychain(self, name):
        """Return secret value from macOS Keychain, or None if absent/unavailable."""
        if not self.security_bin or not os.path.isfile(self.security_bin):
            return None
        for prefix in self.prefixes:
            result = subprocess.run(
                [self.security_bin, "find-generic-password", "-a", self.account, "-s", f"{prefix}:{name}", "-w"],
                capture_output=True, text=True, check=False,
            )
            value = result.stdout.strip()
            if result.returncode == 0 and value:
                return value
        return None

    def load_dotenv(self):
        """Load unset entries from .env into os.environ."""
        if not self.env_path.exists():
            return
        for line in self.env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            cleaned = value.strip().strip('"').strip("'")
            if cleaned:
                os.environ.setdefault(key.strip(), cleaned)

    def load_into_env(self, secret_keys):
        """Populate os.environ from Keychain first, then .env fallback."""
        for key in secret_keys:
            if not os.environ.get(key):
                value = self.get_from_keychain(key)
                if value:
                    os.environ[key] = value
        self.load_dotenv()


def load_secrets(secret_keys, env_path=None):
    """Convenience helper to populate os.environ using default SecretStore."""
    SecretStore(env_path=env_path).load_into_env(secret_keys)

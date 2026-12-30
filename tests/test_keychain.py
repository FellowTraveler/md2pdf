"""Tests for keychain.sh, secrets_helper.py, and llm_helper.py provider fallback."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import llm_helper
import secrets_helper

KEYCHAIN_SH = REPO_ROOT / "keychain.sh"


def _write_fake_security(tmp_dir, store_path):
    """Stub /usr/bin/security backed by a JSON file in tmp_dir."""
    stub = Path(tmp_dir) / "security"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, shlex, sys\n"
        f"store_path = {str(store_path)!r}\n"
        "def load():\n"
        "    try:\n"
        "        return json.loads(open(store_path).read())\n"
        "    except FileNotFoundError:\n"
        "        return {}\n"
        "def save(data):\n"
        "    open(store_path, 'w').write(json.dumps(data))\n"
        "def run_cmd(args):\n"
        "    cmd = args[0]\n"
        "    if cmd == 'find-generic-password':\n"
        "        svc = args[args.index('-s') + 1]\n"
        "        data = load()\n"
        "        if svc not in data:\n"
        "            return 44\n"
        "        if '-w' in args:\n"
        "            print(data[svc])\n"
        "        return 0\n"
        "    if cmd == 'add-generic-password':\n"
        "        svc = args[args.index('-s') + 1]\n"
        "        hex_val = args[args.index('-X') + 1]\n"
        "        data = load()\n"
        "        data[svc] = bytes.fromhex(hex_val).decode('utf-8')\n"
        "        save(data)\n"
        "        return 0\n"
        "    return 1\n"
        "if sys.argv[1:] == ['-i']:\n"
        "    for line in sys.stdin:\n"
        "        parts = shlex.split(line)\n"
        "        if parts:\n"
        "            rc = run_cmd(parts)\n"
        "            if rc != 0:\n"
        "                sys.exit(rc)\n"
        "    sys.exit(0)\n"
        "sys.exit(run_cmd(sys.argv[1:]))\n"
    )
    stub.chmod(0o755)
    return str(stub)


class KeychainShellTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store_path = Path(self._tmp.name) / "store.json"
        self.security_bin = _write_fake_security(self._tmp.name, self.store_path)

    def tearDown(self):
        self._tmp.cleanup()

    def _run_sh(self, snippet, *args):
        env = dict(os.environ)
        env["MD2PDF_SECURITY_BIN"] = self.security_bin
        return subprocess.run(
            ["/bin/bash", "-c", f'source "{KEYCHAIN_SH}"; {snippet}', "_", *args],
            env=env, capture_output=True, text=True,
        )

    def test_set_and_get_roundtrip_with_special_chars_and_long_key(self):
        tricky = 'sk-ant-"quote" $var !@# ' + ("x" * 160)
        res = self._run_sh('keychain_set ANTHROPIC_API_KEY "$1"', tricky)
        self.assertEqual(res.returncode, 0, res.stderr)
        got = self._run_sh('keychain_get ANTHROPIC_API_KEY')
        self.assertEqual(got.returncode, 0)
        self.assertEqual(got.stdout.rstrip("\n"), tricky)
        self.assertEqual(self._run_sh('keychain_has ANTHROPIC_API_KEY').returncode, 0)

    def test_prefers_md2pdf_prefix_over_apikey_prefix(self):
        self.store_path.write_text(json.dumps({
            "apikey:OPENAI_API_KEY": "from-apikey",
            "md2pdf:OPENAI_API_KEY": "from-md2pdf",
        }))
        got = self._run_sh('keychain_get OPENAI_API_KEY')
        self.assertEqual(got.stdout.strip(), "from-md2pdf")

    def test_falls_back_to_apikey_prefix(self):
        self.store_path.write_text(json.dumps({"apikey:OPENROUTER_API_KEY": "from-apikey"}))
        got = self._run_sh('keychain_get OPENROUTER_API_KEY')
        self.assertEqual(got.stdout.strip(), "from-apikey")


class SecretStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store_path = Path(self._tmp.name) / "store.json"
        self.env_file = Path(self._tmp.name) / ".env"
        self.security_bin = _write_fake_security(self._tmp.name, self.store_path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_priority_env_over_keychain_over_dotenv(self):
        self.store_path.write_text(json.dumps({
            "apikey:OPENAI_API_KEY": "kc-openai",
            "md2pdf:ANTHROPIC_API_KEY": "kc-anthropic",
        }))
        self.env_file.write_text(
            "OPENAI_API_KEY=dotenv-openai\n"
            "ELEVENLABS_API_KEY=dotenv-el\n"
            "ELEVENLABS_VOICE_ID=voice-123\n"
        )
        store = secrets_helper.SecretStore(
            env_path=self.env_file, security_bin=self.security_bin, account="tester"
        )
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "env-anthropic"}, clear=True):
            store.load_into_env(("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "ELEVENLABS_API_KEY"))
            self.assertEqual(os.environ["ANTHROPIC_API_KEY"], "env-anthropic")
            self.assertEqual(os.environ["OPENAI_API_KEY"], "kc-openai")
            self.assertEqual(os.environ["ELEVENLABS_API_KEY"], "dotenv-el")
            self.assertEqual(os.environ["ELEVENLABS_VOICE_ID"], "voice-123")


class LlmProviderFallbackTests(unittest.TestCase):
    def _isolated_env(self, env):
        return mock.patch.dict(os.environ, env, clear=True)

    def test_text_complete_falls_back_to_next_provider_on_error(self):
        calls = []

        def fake_provider(provider, prompt, max_tokens):
            calls.append(provider)
            if provider == "anthropic":
                raise RuntimeError("credit balance is too low")
            return "summary ok"

        with self._isolated_env({"ANTHROPIC_API_KEY": "a", "OPENROUTER_API_KEY": "o"}), \
             mock.patch.object(secrets_helper.SecretStore, "load_dotenv"), \
             mock.patch.object(llm_helper, "_text_complete_provider", side_effect=fake_provider):
            result = llm_helper.text_complete("summarize this")
        self.assertEqual(result, "summary ok")
        self.assertEqual(calls, ["anthropic", "openrouter"])

    def test_local_provider_has_top_priority_and_falls_back_to_cloud(self):
        calls = []

        def fake_provider(provider, prompt, max_tokens):
            calls.append(provider)
            if provider == "local":
                raise ConnectionError("server down")
            return "cloud fallback ok"

        env = {
            "MD2PDF_LLM_BASE_URL": "http://127.0.0.1:5846/v1",
            "MD2PDF_LLM_MODEL": "ms/default",
            "ANTHROPIC_API_KEY": "a",
        }
        with self._isolated_env(env), \
             mock.patch.object(llm_helper, "_text_complete_provider", side_effect=fake_provider):
            self.assertEqual(llm_helper.get_providers(), ["local", "anthropic"])
            result = llm_helper.text_complete("hello")
        self.assertEqual(result, "cloud fallback ok")
        self.assertEqual(calls, ["local", "anthropic"])

    def test_local_only_disables_cloud_providers(self):
        env = {
            "MD2PDF_LLM_BASE_URL": "http://127.0.0.1:5846/v1",
            "MD2PDF_LLM_MODEL": "ms/default",
            "MD2PDF_LLM_LOCAL_ONLY": "1",
            "ANTHROPIC_API_KEY": "a",
            "OPENAI_API_KEY": "b",
        }
        with self._isolated_env(env):
            self.assertEqual(llm_helper.get_providers(), ["local"])

    def test_local_vision_model_defaults_to_text_model_or_uses_override(self):
        env = {
            "MD2PDF_LLM_BASE_URL": "http://127.0.0.1:5846/v1",
            "MD2PDF_LLM_MODEL": "ms/default",
        }
        with self._isolated_env(env):
            _, model = llm_helper._openai_client_and_model("local", vision=True)
            self.assertEqual(model, "ms/default")

        env["MD2PDF_LLM_VISION_MODEL"] = "ms/vision-custom"
        with self._isolated_env(env):
            _, model = llm_helper._openai_client_and_model("local", vision=True)
            self.assertEqual(model, "ms/vision-custom")


if __name__ == "__main__":
    unittest.main()

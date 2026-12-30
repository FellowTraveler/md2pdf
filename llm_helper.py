"""Unified LLM interface for md2pdf/pdf2md.
Provider priority: local (MD2PDF_LLM_BASE_URL + MD2PDF_LLM_MODEL) >
                   ANTHROPIC_API_KEY > OPENAI_API_KEY > OPENROUTER_API_KEY
"""
import base64
import os
import sys

LLM_KEYS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY")
TRUTHY = {"1", "true", "yes", "on"}


def _is_truthy(val):
    return (val or "").strip().lower() in TRUTHY


def _ensure_keys_loaded():
    try:
        from secrets_helper import SecretStore, load_secrets
    except ImportError:
        return
    if not os.environ.get("MD2PDF_LLM_BASE_URL"):
        SecretStore().load_dotenv()
    if _is_truthy(os.environ.get("MD2PDF_LLM_LOCAL_ONLY")):
        return
    if not any(os.environ.get(k) for k in LLM_KEYS):
        load_secrets(LLM_KEYS)


def get_providers():
    _ensure_keys_loaded()
    providers = []
    if os.environ.get("MD2PDF_LLM_BASE_URL") and os.environ.get("MD2PDF_LLM_MODEL"):
        providers.append("local")
    if _is_truthy(os.environ.get("MD2PDF_LLM_LOCAL_ONLY")):
        return providers
    if os.environ.get("ANTHROPIC_API_KEY"):
        providers.append("anthropic")
    if os.environ.get("OPENAI_API_KEY"):
        providers.append("openai")
    if os.environ.get("OPENROUTER_API_KEY"):
        providers.append("openrouter")
    return providers


def get_provider():
    providers = get_providers()
    return providers[0] if providers else None


def _openai_client_and_model(provider, vision=False):
    import openai
    if provider == "local":
        client = openai.OpenAI(
            base_url=os.environ["MD2PDF_LLM_BASE_URL"],
            api_key=os.environ.get("MD2PDF_LLM_API_KEY", "local"),
        )
        model = (
            os.environ.get("MD2PDF_LLM_VISION_MODEL") or os.environ["MD2PDF_LLM_MODEL"]
            if vision else os.environ["MD2PDF_LLM_MODEL"]
        )
        return client, model
    if provider == "openai":
        return openai.OpenAI(), ("gpt-4o" if vision else "gpt-4o-mini")
    client = openai.OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
    )
    return client, ("openai/gpt-4o" if vision else "openai/gpt-4o-mini")


def _text_complete_provider(provider, prompt, max_tokens):
    if provider == "anthropic":
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model="claude-haiku-4-5-20251001", max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}])
        return r.content[0].text
    client, model = _openai_client_and_model(provider, vision=False)
    r = client.chat.completions.create(model=model, max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}])
    return r.choices[0].message.content


def text_complete(prompt, max_tokens=16384):
    for provider in get_providers():
        try:
            return _text_complete_provider(provider, prompt, max_tokens)
        except Exception as e:
            print(f"LLM error ({provider}): {e}", file=sys.stderr)
    return None


def _vision_complete_provider(provider, img_b64, media_type, prompt, max_tokens):
    if provider == "anthropic":
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model="claude-sonnet-4-6", max_tokens=max_tokens,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64",
                 "media_type": media_type, "data": img_b64}},
                {"type": "text", "text": prompt}]}])
        return r.content[0].text
    client, model = _openai_client_and_model(provider, vision=True)
    data_url = f"data:{media_type};base64,{img_b64}"
    r = client.chat.completions.create(model=model, max_tokens=max_tokens,
        messages=[{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": data_url}},
            {"type": "text", "text": prompt}]}])
    return r.choices[0].message.content


def vision_complete(image_bytes, media_type, prompt, max_tokens=2048):
    img_b64 = base64.b64encode(image_bytes).decode()
    for provider in get_providers():
        try:
            return _vision_complete_provider(provider, img_b64, media_type, prompt, max_tokens)
        except Exception as e:
            print(f"LLM vision error ({provider}): {e}", file=sys.stderr)
    return None

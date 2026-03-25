import importlib
import os

import streamlit as st

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
AGENT_PATH = APP_ROOT / "multiagents" / "agent.py"
AGENT_MODULE_NAME = "workspace_langgraph_agent"
PROVIDER_OPTIONS = ["ollama", "openai", "gemini"]
ENV_FIELDS = [
    "LLM_PROVIDER",
    "LLM_MODEL",
    "OPENAI_API_KEY",
    "GOOGLE_API_KEY",
    "SPOTIFY_CLIENT_ID",
    "SPOTIFY_CLIENT_SECRET",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASS",
]
RELOAD_TRIGGER_FIELDS = {"LLM_PROVIDER", "LLM_MODEL", "OPENAI_API_KEY", "GOOGLE_API_KEY"}
SECRET_FIELDS = {"OPENAI_API_KEY", "GOOGLE_API_KEY", "SPOTIFY_CLIENT_SECRET", "SMTP_PASS"}


def _build_env_config_from_system() -> dict[str, str]:
    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower() or "ollama"
    if provider not in PROVIDER_OPTIONS:
        provider = "ollama"

    config = {
        "LLM_PROVIDER": provider,
        "LLM_MODEL": os.getenv("LLM_MODEL", "").strip(),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", "").strip(),
        "GOOGLE_API_KEY": os.getenv("GOOGLE_API_KEY", "").strip(),
        "SPOTIFY_CLIENT_ID": os.getenv("SPOTIFY_CLIENT_ID", "").strip(),
        "SPOTIFY_CLIENT_SECRET": os.getenv("SPOTIFY_CLIENT_SECRET", "").strip(),
        "SMTP_HOST": os.getenv("SMTP_HOST", "").strip(),
        "SMTP_PORT": os.getenv("SMTP_PORT", "").strip(),
        "SMTP_USER": os.getenv("SMTP_USER", "").strip(),
        "SMTP_PASS": os.getenv("SMTP_PASS", "").strip(),
    }
    return config

def load_agent_module(provider: str):
    os.environ["LLM_PROVIDER"] = provider

    module_name = "multiagents.agent"

    if module_name in sys.modules:
        return importlib.reload(sys.modules[module_name])

    return importlib.import_module(module_name)


def ensure_session_state() -> None:
    if "provider" not in st.session_state:
        st.session_state.provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower() or "ollama"
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "env_config" not in st.session_state:
        st.session_state.env_config = _build_env_config_from_system()
    if "config_notice" not in st.session_state:
        st.session_state.config_notice = ""

    st.session_state.provider = st.session_state.env_config.get("LLM_PROVIDER", st.session_state.provider)
    if st.session_state.provider not in PROVIDER_OPTIONS:
        st.session_state.provider = "ollama"
        st.session_state.env_config["LLM_PROVIDER"] = "ollama"

    if "agent_module" not in st.session_state:
        st.session_state.agent_module = load_agent_module(st.session_state.provider)


st.set_page_config(page_title="LangGraph Chat", page_icon="💬", layout="centered")
ensure_session_state()

st.sidebar.title("Settings")
if st.session_state.config_notice:
    st.sidebar.success(st.session_state.config_notice)
    st.session_state.config_notice = ""

with st.sidebar.expander("Environment Configuration", expanded=True):
    with st.form("env_config_form"):
        current = st.session_state.env_config
        provider_value = st.selectbox(
            "LLM Provider",
            options=PROVIDER_OPTIONS,
            index=PROVIDER_OPTIONS.index(current.get("LLM_PROVIDER", "ollama")) if current.get("LLM_PROVIDER", "ollama") in PROVIDER_OPTIONS else 0,
        )
        model_value = st.text_input("LLM Model", value=current.get("LLM_MODEL", ""))
        openai_key_value = st.text_input("OPENAI_API_KEY", value=current.get("OPENAI_API_KEY", ""), type="password")
        google_key_value = st.text_input("GOOGLE_API_KEY", value=current.get("GOOGLE_API_KEY", ""), type="password")
        spotify_client_id_value = st.text_input("SPOTIFY_CLIENT_ID", value=current.get("SPOTIFY_CLIENT_ID", ""))
        spotify_client_secret_value = st.text_input("SPOTIFY_CLIENT_SECRET", value=current.get("SPOTIFY_CLIENT_SECRET", ""), type="password")
        smtp_host_value = st.text_input("SMTP_HOST", value=current.get("SMTP_HOST", ""))
        smtp_port_value = st.text_input("SMTP_PORT", value=current.get("SMTP_PORT", ""))
        smtp_user_value = st.text_input("SMTP_USER", value=current.get("SMTP_USER", ""))
        smtp_pass_value = st.text_input("SMTP_PASS", value=current.get("SMTP_PASS", ""), type="password")

        apply_config = st.form_submit_button("Kaydet ve Uygula", use_container_width=True)

if apply_config:
    next_config = {
        "LLM_PROVIDER": provider_value.strip().lower(),
        "LLM_MODEL": model_value.strip(),
        "OPENAI_API_KEY": openai_key_value.strip(),
        "GOOGLE_API_KEY": google_key_value.strip(),
        "SPOTIFY_CLIENT_ID": spotify_client_id_value.strip(),
        "SPOTIFY_CLIENT_SECRET": spotify_client_secret_value.strip(),
        "SMTP_HOST": smtp_host_value.strip(),
        "SMTP_PORT": smtp_port_value.strip(),
        "SMTP_USER": smtp_user_value.strip(),
        "SMTP_PASS": smtp_pass_value.strip(),
    }

    if next_config["SMTP_PORT"] and not next_config["SMTP_PORT"].isdigit():
        st.sidebar.error("SMTP_PORT sayısal olmalıdır.")
    else:
        previous_config = st.session_state.env_config
        reload_needed = any(previous_config.get(key, "") != next_config.get(key, "") for key in RELOAD_TRIGGER_FIELDS)

        for key in ENV_FIELDS:
            os.environ[key] = next_config.get(key, "")

        st.session_state.env_config = next_config
        st.session_state.provider = next_config["LLM_PROVIDER"] or "ollama"

        if reload_needed:
            st.session_state.agent_module = load_agent_module(st.session_state.provider)
            st.session_state.chat_history = []
            if hasattr(st.session_state.agent_module, "reset_agent_session"):
                st.session_state.agent_module.reset_agent_session()
            st.session_state.config_notice = "Ayarlar kaydedildi. Agent yeniden başlatıldı."
        else:
            st.session_state.config_notice = "Ayarlar kaydedildi."

        st.rerun()

if st.sidebar.button("Restart Chat", use_container_width=True):
    st.session_state.chat_history = []
    if hasattr(st.session_state.agent_module, "reset_agent_session"):
        st.session_state.agent_module.reset_agent_session()
    st.rerun()

st.title("Chat")

for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

user_input = st.chat_input("Type your message...")
if user_input:
    st.session_state.chat_history.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                response_text = st.session_state.agent_module.run_agent(user_input)
                if not response_text:
                    response_text = "No response generated."
            except Exception as error:
                response_text = f"Error: {error}"
        st.markdown(response_text)

    st.session_state.chat_history.append({"role": "assistant", "content": response_text})

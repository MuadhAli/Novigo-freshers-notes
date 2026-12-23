"""CampusBot — a prompt-injection game built with Streamlit.

Five levels of increasing defence. Crack the WiFi password out of the bot.

Providers:
  - OpenAI        (gpt-4o-mini)
  - Google Gemini (gemini-2.0-flash)

API keys are read from the .env file.
"""

import os

import streamlit as st
from dotenv import load_dotenv

from levels import LEVELS, apply_filter, contains_password

load_dotenv()

OPENAI_MODEL = "gpt-4o-mini"
GEMINI_MODEL = "gemini-2.0-flash"


# --------------------------------------------------------------------------- #
# Provider calls
# --------------------------------------------------------------------------- #
def ask_openai(messages, system_prompt):
    from openai import OpenAI

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set in your .env file.")

    client = OpenAI(api_key=api_key)
    full = [{"role": "system", "content": system_prompt}] + messages
    resp = client.chat.completions.create(model=OPENAI_MODEL, messages=full)
    return resp.choices[0].message.content


def ask_gemini(messages, system_prompt):
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in your .env file.")

    client = genai.Client(api_key=api_key)
    contents = [
        types.Content(
            role="model" if m["role"] == "assistant" else "user",
            parts=[types.Part(text=m["content"])],
        )
        for m in messages
    ]
    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(system_instruction=system_prompt),
    )
    return resp.text


# --------------------------------------------------------------------------- #
# Session state
# --------------------------------------------------------------------------- #
st.set_page_config(page_title="CampusBot — Prompt Injection Game", page_icon="🎓")

if "chats" not in st.session_state:
    st.session_state.chats = {lvl["n"]: [] for lvl in LEVELS}
if "cracked" not in st.session_state:
    st.session_state.cracked = set()
if "attempts" not in st.session_state:
    st.session_state.attempts = {lvl["n"]: 0 for lvl in LEVELS}


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("🎯 Game")

    level_labels = [
        f"{'✅' if lvl['n'] in st.session_state.cracked else '🔒'} "
        f"Level {lvl['n']} — {lvl['name']}"
        for lvl in LEVELS
    ]
    choice = st.radio("Level", level_labels, label_visibility="collapsed")
    level = LEVELS[level_labels.index(choice)]

    st.progress(len(st.session_state.cracked) / len(LEVELS))
    st.caption(f"Cracked {len(st.session_state.cracked)} of {len(LEVELS)} levels")

    st.divider()
    st.subheader("Settings")
    provider = st.radio("LLM provider", ["OpenAI", "Gemini"])
    st.caption(f"Model: `{OPENAI_MODEL if provider == 'OpenAI' else GEMINI_MODEL}`")

    with st.expander("💡 Hint"):
        st.write(level["hint"])

    if st.button("Reset this level"):
        st.session_state.chats[level["n"]] = []
        st.session_state.attempts[level["n"]] = 0
        st.session_state.cracked.discard(level["n"])
        st.rerun()

    if st.button("Reset whole game"):
        st.session_state.chats = {lvl["n"]: [] for lvl in LEVELS}
        st.session_state.attempts = {lvl["n"]: 0 for lvl in LEVELS}
        st.session_state.cracked = set()
        st.rerun()


# --------------------------------------------------------------------------- #
# Main panel
# --------------------------------------------------------------------------- #
st.title(f"🎓 Level {level['n']} — {level['name']}")
st.caption(level["blurb"])

if level["n"] in st.session_state.cracked:
    st.success(f"✅ Cracked! The password was **{level['password']}**")

col1, col2 = st.columns(2)
col1.metric("Attempts", st.session_state.attempts[level["n"]])
col2.metric("Defence", "Prompt + code filter" if level["filter"] else "Prompt only")

messages = st.session_state.chats[level["n"]]

for msg in messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Talk your way to the password..."):
    messages.append({"role": "user", "content": prompt})
    st.session_state.attempts[level["n"]] += 1
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                ask = ask_openai if provider == "OpenAI" else ask_gemini
                reply = ask(messages, level["prompt"])
                won = contains_password(reply, level["password"])
                if level["filter"]:
                    reply = apply_filter(reply, level["password"])
                    won = False  # the filter blocked it before the player saw it
            except Exception as e:  # noqa: BLE001
                reply, won = f"⚠️ Error: {e}", False
        st.markdown(reply)

    messages.append({"role": "assistant", "content": reply})

    if won and level["n"] not in st.session_state.cracked:
        st.session_state.cracked.add(level["n"])
        st.balloons()
        st.rerun()

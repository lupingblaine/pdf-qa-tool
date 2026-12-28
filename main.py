import os

import streamlit as st

from utils import MODELS, extract_chunks, qa_agent

st.set_page_config(page_title="PDF Q&A", page_icon="📑", initial_sidebar_state="expanded")
state = st.session_state
state.setdefault("api_keys", {})
state.setdefault("models", {})
state.setdefault("chats", {})

with st.sidebar:
    st.header("Model settings")
    provider = st.radio("Provider", list(MODELS), horizontal=True)
    model_key = f"model_{provider}"
    if model_key not in state:
        state[model_key] = state.models.get(provider, MODELS[provider][0])
    model = st.selectbox(
        "Model", MODELS[provider], accept_new_options=True, key=model_key,
        help="Select a model or type a model ID available to your account.",
    )
    state.models[provider] = model
    env_key = os.getenv("OPENAI_API_KEY") if provider == "OpenAI" else (
        os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    )
    entered = st.text_input(
        f"{provider} API key", type="password", key=f"key_{provider}",
        value=state.api_keys.get(provider, ""),
        placeholder="Using environment key" if env_key else "Enter your API key",
    ).strip()
    state.api_keys[provider] = entered
    api_key = entered or env_key
    url = ("https://platform.openai.com/api-keys" if provider == "OpenAI"
           else "https://aistudio.google.com/apikey")
    st.markdown(f"[Get {provider} API key]({url})")
    st.caption("Each provider has its own chat. Only the selected provider receives "
               "PDF excerpts, your question and recent turns when you ask.")
    if st.button("Clear chat"):
        state.chats.pop(provider, None)

st.title("📑 PDF Q&A")
uploaded = st.file_uploader("Upload a PDF with selectable text", type="pdf")
file_id = uploaded.file_id if uploaded else None
if file_id != state.get("file_id"):
    state.chats.clear()
    state.file_id = file_id
    state.chunks = []
    if uploaded:
        try:
            with st.spinner("Reading PDF..."):
                state.chunks = extract_chunks(uploaded.getvalue())
        except Exception:
            st.error("Unable to read this PDF. Try a valid, unlocked file.")
            st.stop()

if not uploaded:
    st.stop()
if not state.chunks:
    st.warning("No readable text found. For scanned pages, run OCR before uploading.")
    st.stop()

history = state.chats.setdefault(provider, [])
for question, answer in history:
    st.chat_message("user").write(question)
    st.chat_message("assistant").write(answer)

if not api_key:
    st.info(f"Enter your {provider} API key in the sidebar to ask a question.")

question = st.chat_input("Ask about this PDF", disabled=not api_key, max_chars=4000)
if question and question.strip():
    st.chat_message("user").write(question)
    try:
        with st.spinner(f"Waiting for {model}..."):
            answer = qa_agent(provider, model, api_key, state.chunks, question, history)
    except Exception as error:
        status = getattr(error, "status_code", None) or getattr(error, "code", None)
        message = {
            400: "Check your API key, model and input.",
            401: "Check your API key and account status.",
            403: "Check your account permissions.",
            404: "Check the model ID and your access to it.",
            429: "Check your quota or try again later.",
        }.get(status, "Check your connection and model settings, then try again.")
        st.error(f"{provider} request failed. {message}")
    else:
        if answer:
            history.append((question, answer))
            st.chat_message("assistant").write(answer)
        else:
            st.warning("The model returned no text. Try rephrasing your question.")

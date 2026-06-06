import os
from pathlib import Path
from typing import Any

import requests
import streamlit as st


DEFAULT_BACKEND_URL = "http://127.0.0.1:8001"
REQUEST_TIMEOUT = 120


def get_backend_url() -> str:
    return os.getenv("MEDICAL_AI_BACKEND_URL", DEFAULT_BACKEND_URL).rstrip("/")


def request_json(method: str, path: str, **kwargs: Any) -> tuple[bool, dict[str, Any]]:
    url = f"{get_backend_url()}{path}"

    try:
        response = requests.request(
            method=method,
            url=url,
            timeout=REQUEST_TIMEOUT,
            **kwargs,
        )
    except requests.RequestException as exc:
        return False, {"detail": f"Backend request failed: {exc}"}

    try:
        payload = response.json()
    except ValueError:
        payload = {"detail": response.text or "Backend returned no response body."}

    if response.ok:
        return True, payload

    return False, payload


def check_backend_health() -> tuple[bool, str]:
    ok, payload = request_json("GET", "/health")
    if ok:
        return True, payload.get("message", "Backend is healthy.")
    return False, str(payload.get("detail", "Backend is not reachable."))


def upload_pdf(uploaded_file) -> tuple[bool, dict[str, Any]]:
    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            "application/pdf",
        )
    }
    return request_json("POST", "/pdf/upload", files=files)


def ask_question(question: str, top_k: int) -> tuple[bool, dict[str, Any]]:
    return request_json("POST", "/ask", json={"question": question, "top_k": top_k})


def render_source(source: dict[str, Any], index: int) -> None:
    source_name = Path(str(source.get("source", "unknown"))).name
    page = source.get("page", "unknown")
    chunk_number = source.get("chunk_number", "unknown")
    score = source.get("score")

    if isinstance(score, int | float):
        score_text = f"{score:.3f}"
    else:
        score_text = "n/a"

    st.markdown(
        f"""
        <div class="source-row">
            <strong>Source {index}</strong>
            <span>{source_name}</span>
            <span>Page {page}</span>
            <span>Chunk {chunk_number}</span>
            <span>Score {score_text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: #f7f8f5;
            color: #19201c;
        }

        [data-testid="stHeader"] {
            background: rgba(247, 248, 245, 0.92);
        }

        .block-container {
            max-width: 1080px;
            padding-top: 2rem;
            padding-bottom: 3rem;
        }

        .app-title {
            margin-bottom: 0.25rem;
            font-size: 2.2rem;
            font-weight: 760;
            letter-spacing: 0;
        }

        .app-subtitle {
            max-width: 760px;
            margin-bottom: 1.5rem;
            color: #536057;
            font-size: 1rem;
            line-height: 1.5;
        }

        .status-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.25rem 0.6rem;
            border: 1px solid #cad2c5;
            border-radius: 999px;
            color: #2b3a2f;
            background: #eef2ea;
            font-size: 0.86rem;
        }

        .source-row {
            display: grid;
            grid-template-columns: 90px minmax(180px, 1fr) 80px 90px 90px;
            gap: 0.75rem;
            align-items: center;
            padding: 0.65rem 0;
            border-bottom: 1px solid #d9ded5;
            color: #27312b;
            font-size: 0.9rem;
        }

        .source-row span {
            overflow-wrap: anywhere;
        }

        div[data-testid="stForm"] {
            border: 1px solid #d9ded5;
            border-radius: 8px;
            padding: 1rem 1rem 0.5rem;
            background: #ffffff;
        }

        .stButton > button,
        .stDownloadButton > button {
            border-radius: 6px;
            border-color: #314c3a;
            background: #314c3a;
            color: #ffffff;
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover {
            border-color: #223728;
            background: #223728;
            color: #ffffff;
        }

        @media (max-width: 760px) {
            .source-row {
                grid-template-columns: 1fr;
                gap: 0.2rem;
            }

            .app-title {
                font-size: 1.65rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def initialize_state() -> None:
    if "last_upload" not in st.session_state:
        st.session_state.last_upload = None
    if "last_answer" not in st.session_state:
        st.session_state.last_answer = None


def main() -> None:
    st.set_page_config(
        page_title="Medical AI Assistant",
        page_icon="",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_styles()
    initialize_state()

    backend_url = get_backend_url()
    backend_ok, backend_message = check_backend_health()

    with st.sidebar:
        st.subheader("Backend")
        st.code(backend_url, language="text")
        if backend_ok:
            st.success(backend_message)
        else:
            st.error(backend_message)
        st.divider()
        top_k = st.slider("Retrieved chunks", min_value=1, max_value=10, value=3)

    st.markdown('<h1 class="app-title">Medical AI Assistant</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="app-subtitle">Upload a medical PDF, index it into Pinecone, then ask questions grounded in the retrieved document chunks.</p>',
        unsafe_allow_html=True,
    )

    st.markdown(
        f'<span class="status-pill">Backend {"connected" if backend_ok else "offline"}</span>',
        unsafe_allow_html=True,
    )

    upload_col, ask_col = st.columns([0.95, 1.05], gap="large")

    with upload_col:
        st.header("Upload")
        uploaded_file = st.file_uploader("PDF document", type=["pdf"])
        if not backend_ok:
            st.warning("Start the FastAPI backend before uploading a PDF.")
        elif uploaded_file is None:
            st.info("Choose a PDF file to enable upload and indexing.")

        with st.form("upload_form", clear_on_submit=False):
            upload_submitted = st.form_submit_button(
                "Upload and index",
                disabled=not backend_ok or uploaded_file is None,
            )

        if upload_submitted and uploaded_file is not None:
            with st.spinner("Uploading and indexing PDF..."):
                ok, payload = upload_pdf(uploaded_file)

            if ok:
                st.session_state.last_upload = payload
                st.success(payload.get("message", "PDF indexed successfully."))
            else:
                st.error(payload.get("detail", "Upload failed."))

        if st.session_state.last_upload:
            file_info = st.session_state.last_upload.get("file", {})
            st.metric(
                "Vectors indexed",
                st.session_state.last_upload.get("vectors_indexed", 0),
            )
            st.caption(f"Saved file: {file_info.get('saved_filename', 'unknown')}")

    with ask_col:
        st.header("Ask")
        question = st.text_area(
            "Question",
            placeholder="What is diabetes?",
            height=110,
        )
        if not backend_ok:
            st.warning("Start the FastAPI backend before asking a question.")
        elif not question.strip():
            st.info("Type a question to enable MediBot.")

        with st.form("ask_form", clear_on_submit=False):
            ask_submitted = st.form_submit_button(
                "Ask MediBot",
                disabled=not backend_ok or not question.strip(),
            )

        if ask_submitted and question.strip():
            with st.spinner("Retrieving context and generating answer..."):
                ok, payload = ask_question(question.strip(), top_k)

            if ok:
                st.session_state.last_answer = payload
            else:
                st.error(payload.get("detail", "Question answering failed."))

        if st.session_state.last_answer:
            answer_payload = st.session_state.last_answer
            st.subheader("Answer")
            st.write(answer_payload.get("answer", ""))

            sources = answer_payload.get("sources", [])
            if sources:
                st.subheader("Sources")
                for index, source in enumerate(sources, start=1):
                    render_source(source, index)


if __name__ == "__main__":
    main()

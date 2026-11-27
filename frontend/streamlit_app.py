import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"
UPLOAD_URL = f"{API_URL}/documents/upload"
ASK_URL = f"{API_URL}/chat/ask"
TIMEOUT = 120


def error_message(response: requests.Response) -> str:
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None
    return detail or response.text or f"HTTP {response.status_code}"


def ask_question(question: str) -> str:
    try:
        response = requests.post(ASK_URL, json={"question": question}, timeout=TIMEOUT)
    except requests.RequestException as exc:
        return f"Could not reach the API: {exc}"

    if response.status_code != 200:
        return f"Request failed ({response.status_code}): {error_message(response)}"

    return response.json()["answer"]


st.set_page_config(page_title="Document RAG Chat")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "document_name" not in st.session_state:
    st.session_state.document_name = None
if "chunks_stored" not in st.session_state:
    st.session_state.chunks_stored = None

st.title("Document RAG Chat")

with st.sidebar:
    st.header("Upload document")
    uploaded_file = st.file_uploader("Choose a PDF or DOCX file", type=["pdf", "docx"])

    if uploaded_file is not None and st.button("Upload"):
        files = {
            "file": (
                uploaded_file.name,
                uploaded_file.getvalue(),
                uploaded_file.type or "application/octet-stream",
            )
        }

        try:
            response = requests.post(UPLOAD_URL, files=files, timeout=TIMEOUT)
        except requests.RequestException as exc:
            st.error(f"Could not reach the API: {exc}")
        else:
            if response.status_code == 200:
                data = response.json()
                st.session_state.document_name = data["filename"]
                st.session_state.chunks_stored = data["chunks_stored"]
                st.success(data["message"])
            else:
                st.error(f"Upload failed ({response.status_code}): {error_message(response)}")

    if st.session_state.document_name:
        st.info(
            f"Active document: {st.session_state.document_name} "
            f"({st.session_state.chunks_stored} chunks)"
        )

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask a question about your document")

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching the document and generating an answer..."):
            answer = ask_question(question)
        st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})

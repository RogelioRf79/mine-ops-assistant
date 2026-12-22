"""Mine Ops Assistant: Streamlit front end. Run: streamlit run app.py   (after `az login`)"""
import atexit
import re
import time

import streamlit as st

from agent import agent_session

EXAMPLES = [
    "Which trucks had repeated GPS faults in the week of November 8 to 14?",
    "What caused the delay on the November 9 day shift, and how long was it?",
    "Which actions were still open at the end of the period?",
    "What was the copper grade of the ore sent to Crusher 1 on November 8?",
]
DAYS = [f"2026-11-{d:02d}" for d in range(1, 15)]

st.set_page_config(page_title="Mine Ops Assistant", page_icon="⛏️", layout="wide")


@st.cache_resource(show_spinner="Starting the agent...")
def get_ask():
    ctx = agent_session()  # creates a temporary agent version
    ask = ctx.__enter__()
    atexit.register(lambda: ctx.__exit__(None, None, None))  # deletes it when the app stops
    return ask


def clean(text):
    return re.sub(r"\s*【[^】]*】", "", text)  # drop inline citation marks; the Sources line stays


def run(question):
    for wait in (20, 40, 0):  # 429 rate limit: wait and retry
        try:
            text, used = get_ask()(question)
            return clean(text), used
        except Exception as e:
            if "429" not in str(e) or not wait:
                return f"Error: {e}", []
            time.sleep(wait)


st.title("⛏️ Mine Ops Assistant")
st.caption("Cerro Azul Copper, 1 to 14 November 2026. Synthetic data. Answers cite their source files "
           "and say \"Not in the reports.\" when the data does not contain the answer.")

if "chat" not in st.session_state:
    st.session_state.chat = []  # (role, text, tools)
pending = None

with st.sidebar:
    st.header("Morning handover")
    day = st.selectbox("Date", DAYS, index=4)
    shift = st.radio("Shift", ["Night", "Day"], horizontal=True)
    if st.button("Draft handover", type="primary"):
        pending = f"Draft the morning handover for the {day} {shift.lower()} shift."
    st.header("Try a question")
    for i, ex in enumerate(EXAMPLES):
        if st.button(ex, key=f"ex{i}"):
            pending = ex
    if st.button("Clear chat"):
        st.session_state.chat = []
        st.rerun()

for role, text, used in st.session_state.chat:
    with st.chat_message(role):
        st.markdown(text)
        if used:
            with st.expander("How it was answered"):
                for u in used:
                    st.code(u, language="text")

pending = st.chat_input("Ask about production, equipment, delays, safety or open actions") or pending
if pending:
    st.session_state.chat.append(("user", pending, []))
    with st.chat_message("user"):
        st.markdown(pending)
    with st.chat_message("assistant"):
        with st.spinner("Reading the reports..."):
            text, used = run(pending)
        st.markdown(text)
        if used:
            with st.expander("How it was answered"):
                for u in used:
                    st.code(u, language="text")
    st.session_state.chat.append(("assistant", text, used))

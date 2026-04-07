"""
Agentic Document Analyst — Professional UI
"""

import streamlit as st
import requests
import json
import time

API_URL = "http://localhost:8000"

st.set_page_config(page_title="Agentic Document Analyst", page_icon="🤖", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    .stApp { font-family: 'Inter', sans-serif; }
    .block-container { max-width: 1100px; padding-top: 2rem; }
    #MainMenu, footer, header { visibility: hidden; }
    .hero { padding: 1.5rem 2rem; border-radius: 16px; background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); margin-bottom: 1.5rem; border: 1px solid #334155; }
    .hero h1 { color: #f8fafc; font-size: 1.75rem; font-weight: 700; margin: 0 0 4px 0; letter-spacing: -0.02em; }
    .hero p { color: #94a3b8; font-size: 0.9rem; margin: 0; }
    .hero-badge { display: inline-block; background: rgba(139,92,246,0.15); color: #a78bfa; padding: 3px 12px; border-radius: 20px; font-size: 0.75rem; font-weight: 600; margin-bottom: 8px; border: 1px solid rgba(139,92,246,0.25); }
    .metric-row { display: grid; grid-template-columns: repeat(4,1fr); gap: 12px; margin-bottom: 1.5rem; }
    .metric-card { padding: 16px 20px; border-radius: 12px; border: 1px solid #e2e8f0; background: #ffffff; }
    .metric-value { font-size: 1.5rem; font-weight: 700; color: #0f172a; line-height: 1.2; }
    .metric-label { font-size: 0.75rem; font-weight: 500; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em; margin-top: 2px; }
    .metric-card.purple { border-left: 3px solid #8b5cf6; }
    .metric-card.blue { border-left: 3px solid #3b82f6; }
    .metric-card.green { border-left: 3px solid #10b981; }
    .metric-card.amber { border-left: 3px solid #f59e0b; }
    .agent-step { padding: 12px 16px; border-radius: 10px; margin: 8px 0; font-size: 0.85rem; line-height: 1.6; display: flex; align-items: flex-start; gap: 10px; }
    .agent-step .step-icon { min-width: 28px; height: 28px; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 0.8rem; font-weight: 600; }
    .step-thinking { background: rgba(139,92,246,0.08); border: 1px solid rgba(139,92,246,0.15); }
    .step-thinking .step-icon { background: rgba(139,92,246,0.15); color: #7c3aed; }
    .step-tool { background: rgba(16,185,129,0.08); border: 1px solid rgba(16,185,129,0.15); }
    .step-tool .step-icon { background: rgba(16,185,129,0.15); color: #059669; }
    .doc-card { padding: 10px 14px; border-radius: 10px; border: 1px solid #e2e8f0; background: #f8fafc; margin: 6px 0; display: flex; align-items: center; gap: 10px; }
    .doc-icon { width: 36px; height: 36px; border-radius: 8px; background: rgba(59,130,246,0.1); display: flex; align-items: center; justify-content: center; font-size: 1rem; }
    .doc-name { font-weight: 600; font-size: 0.85rem; color: #1e293b; }
    .doc-meta { font-size: 0.75rem; color: #64748b; }
    .status-badge { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; border-radius: 20px; font-size: 0.75rem; font-weight: 600; }
    .status-connected { background: rgba(16,185,129,0.1); color: #059669; border: 1px solid rgba(16,185,129,0.2); }
    .status-dot { width: 6px; height: 6px; border-radius: 50%; background: #10b981; }
    .sidebar-title { font-size: 1.1rem; font-weight: 700; color: #0f172a; margin-bottom: 4px; }
    .sidebar-subtitle { font-size: 0.8rem; color: #64748b; margin-bottom: 16px; }
    .sidebar-section { font-size: 0.7rem; font-weight: 600; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.08em; margin: 16px 0 8px 0; }
    .empty-state { text-align: center; padding: 3rem 2rem; border: 2px dashed #e2e8f0; border-radius: 16px; margin: 2rem 0; }
    .empty-state h3 { color: #1e293b; font-size: 1.2rem; margin: 12px 0 8px; }
    .empty-state p { color: #64748b; font-size: 0.9rem; max-width: 500px; margin: 0 auto; line-height: 1.6; }
    .powered-by { text-align: center; padding: 16px 0; font-size: 0.7rem; color: #94a3b8; margin-top: 2rem; border-top: 1px solid #f1f5f9; }
    .powered-by a { color: #64748b; text-decoration: none; }
</style>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "documents" not in st.session_state:
    st.session_state.documents = []

def check_health():
    try:
        return requests.get(f"{API_URL}/health", timeout=3).json()
    except Exception:
        return None

with st.sidebar:
    st.markdown('<div class="sidebar-title">Agentic Document Analyst</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-subtitle">Multi-step AI reasoning for document analysis</div>', unsafe_allow_html=True)
    health = check_health()
    if health:
        st.markdown(f'<div class="status-badge status-connected"><span class="status-dot"></span>Connected — {health["documents_loaded"]} docs</div>', unsafe_allow_html=True)
    else:
        st.error("Backend offline. Run:\n```\nuvicorn agent.main:app --reload\n```")
        st.stop()
    st.markdown('<div class="sidebar-section">Upload documents</div>', unsafe_allow_html=True)
    uploaded_files = st.file_uploader("Drop files here", type=["pdf","png","jpg","jpeg","tiff","bmp"], accept_multiple_files=True, label_visibility="collapsed")
    if uploaded_files:
        for f in uploaded_files:
            if f.name in [d.get("filename") for d in st.session_state.documents]:
                continue
            with st.spinner(f"Processing {f.name}..."):
                try:
                    resp = requests.post(f"{API_URL}/upload", files={"file": (f.name, f.getvalue())}, timeout=120)
                    if resp.status_code == 200:
                        st.session_state.documents.append(resp.json())
                        st.success(f"{f.name} ready")
                    else:
                        st.error(resp.json().get("detail","Error"))
                except Exception as e:
                    st.error(str(e))
    if st.session_state.documents:
        st.markdown('<div class="sidebar-section">Loaded documents</div>', unsafe_allow_html=True)
        for doc in st.session_state.documents:
            st.markdown(f'<div class="doc-card"><div class="doc-icon">📄</div><div><div class="doc-name">{doc["filename"]}</div><div class="doc-meta">{doc["pages"]}p · {doc["chars"]:,} chars · {doc["method"]}</div></div></div>', unsafe_allow_html=True)
        st.markdown("")
        if st.button("Clear all documents", type="secondary", use_container_width=True):
            requests.delete(f"{API_URL}/clear", timeout=10)
            st.session_state.documents = []
            st.session_state.messages = []
            st.rerun()
    st.markdown('<div class="sidebar-section">Quick tasks</div>', unsafe_allow_html=True)
    for task in ["Summarize all documents","Compare pricing across documents","Find discrepancies or unusual items","Extract all dates and amounts","List contacts and references"]:
        if st.button(f"→ {task}", key=task, use_container_width=True):
            st.session_state.pending_task = task
            st.rerun()
    st.markdown('<div class="powered-by">Built with LangGraph · LangChain · Groq<br><a href="https://github.com/GouravJr">Gourav Srinivasalu</a> · Universitat Passau</div>', unsafe_allow_html=True)

st.markdown('<div class="hero"><div class="hero-badge">AI Agent</div><h1>Agentic Document Analyst</h1><p>Upload documents. Give a task. Watch the agent think, plan, use tools, and deliver a complete analysis.</p></div>', unsafe_allow_html=True)

if st.session_state.documents:
    tc = sum(1 for m in st.session_state.messages if m["role"]=="assistant")
    tt = sum(m.get("tool_calls",0) for m in st.session_state.messages if m["role"]=="assistant")
    tp = sum(d["pages"] for d in st.session_state.documents)
    st.markdown(f'<div class="metric-row"><div class="metric-card purple"><div class="metric-value">{len(st.session_state.documents)}</div><div class="metric-label">Documents</div></div><div class="metric-card blue"><div class="metric-value">{tp}</div><div class="metric-label">Pages analyzed</div></div><div class="metric-card green"><div class="metric-value">{tc}</div><div class="metric-label">Tasks completed</div></div><div class="metric-card amber"><div class="metric-value">{tt}</div><div class="metric-label">Tool calls made</div></div></div>', unsafe_allow_html=True)

def render_steps(steps, tool_calls_count, elapsed=None):
    label = f"Agent reasoning · {tool_calls_count} tool calls"
    if elapsed:
        label += f" · {elapsed:.1f}s"
    with st.expander(label):
        n = 0
        for step in steps:
            if step["type"] == "tool_call":
                n += 1
                args = json.dumps(step["input"], ensure_ascii=False)
                st.markdown(f'<div class="agent-step step-thinking"><div class="step-icon">{n}</div><div><strong>{step["tool"]}</strong><br><code>{args}</code></div></div>', unsafe_allow_html=True)
            elif step["type"] == "tool_result":
                out = step.get("output","")[:250]
                st.markdown(f'<div class="agent-step step-tool"><div class="step-icon">✓</div><div><strong>{step["tool"]}</strong> returned<br>{out}</div></div>', unsafe_allow_html=True)

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("steps"):
            render_steps(msg["steps"], msg["tool_calls"])

pending = st.session_state.pop("pending_task", None)
prompt = pending or st.chat_input("Give the agent a task...")

if prompt:
    if not st.session_state.documents:
        st.warning("Upload at least one document first.")
    else:
        st.session_state.messages.append({"role":"user","content":prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            status = st.empty()
            status.markdown("🧠 Agent is planning approach...")
            try:
                start = time.time()
                resp = requests.post(f"{API_URL}/task", json={"task":prompt}, timeout=120)
                if resp.status_code == 200:
                    data = resp.json()
                    elapsed = time.time() - start
                    status.empty()
                    st.markdown(data["answer"])
                    if data.get("steps"):
                        render_steps(data["steps"], data["tool_calls_count"], elapsed)
                    st.session_state.messages.append({"role":"assistant","content":data["answer"],"steps":data.get("steps",[]),"tool_calls":data.get("tool_calls_count",0)})
                else:
                    status.empty()
                    st.error(resp.json().get("detail","Error"))
            except Exception as e:
                status.empty()
                st.error(f"Connection error: {str(e)}")
elif not st.session_state.documents and not st.session_state.messages:
    st.markdown('<div class="empty-state"><div style="font-size:2.5rem;">📄</div><h3>Upload documents to get started</h3><p>Drop PDFs or images in the sidebar. The agent will read them, extract data, compare across documents, and deliver a structured analysis.</p></div>', unsafe_allow_html=True)
    st.markdown("")
    st.markdown("**How is this different from ChatGPT?**")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('<div class="metric-card" style="text-align:center;padding:20px;"><div style="font-size:1.5rem;margin-bottom:8px;">🧠</div><div style="font-weight:600;color:#1e293b;margin-bottom:4px;">It plans</div><div class="doc-meta">Breaks tasks into multi-step execution plans</div></div>', unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="metric-card" style="text-align:center;padding:20px;"><div style="font-size:1.5rem;margin-bottom:8px;">🔧</div><div style="font-weight:600;color:#1e293b;margin-bottom:4px;">It uses tools</div><div class="doc-meta">5 tools for reading, extracting, searching, comparing</div></div>', unsafe_allow_html=True)
    with c3:
        st.markdown('<div class="metric-card" style="text-align:center;padding:20px;"><div style="font-size:1.5rem;margin-bottom:8px;">📊</div><div style="font-weight:600;color:#1e293b;margin-bottom:4px;">It reasons</div><div class="doc-meta">Analyzes results, finds patterns, explains conclusions</div></div>', unsafe_allow_html=True)

"""
Agentic Document Analyst — LangGraph Agent.

This is the brain of the system. It receives a task from the user,
plans which tools to use, executes them step by step, and delivers
a final analysis.

Uses LangGraph's ReAct pattern:
  Observe → Think → Act → Observe → Think → Act → ... → Final Answer
"""

import logging
from typing import Optional

from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from agent.config import GROQ_API_KEY, LLM_MODEL, MAX_AGENT_STEPS
from tools.agent_tools import ALL_TOOLS

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert document analyst agent. You autonomously analyze documents to complete tasks.

RULES:
1. Always start by calling list_uploaded_documents to see what's available.
2. Read documents before analyzing them — don't guess content.
3. When comparing documents, use extract_structured_data on each one first, then use compare_documents.
4. When searching for specific information, use search_across_documents.
5. Be thorough — check all documents, not just the first one.
6. Structure your final answer clearly with sections, bullet points, and specific data from the documents.
7. If you find discrepancies or issues, flag them prominently.
8. Always cite which document your findings come from.

You have these tools:
- list_uploaded_documents: See all available documents
- read_document: Read a specific document's full text (needs doc_id)
- extract_structured_data: Extract dates, amounts, emails, IBANs (needs doc_id)
- search_across_documents: Semantic search across all documents (needs query)
- compare_documents: Compare a specific field across documents (needs field name)

Think step by step. Plan your approach before executing."""


class DocumentAgent:
    """
    Autonomous document analysis agent.

    Usage:
        agent = DocumentAgent()
        result = agent.run("Compare the pricing in all uploaded invoices")
    """

    def __init__(self):
        if not GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not set. Add it to your .env file.")

        self._llm = ChatGroq(
            api_key=GROQ_API_KEY,
            model_name=LLM_MODEL,
            temperature=0.1,
            max_tokens=2048,
        )

        self._agent = create_react_agent(
            model=self._llm,
            tools=ALL_TOOLS,
            prompt=SYSTEM_PROMPT,
        )

    def run(self, task: str) -> dict:
        """
        Run the agent on a task. Returns the final answer and all intermediate steps.

        Args:
            task: Natural language task (e.g., "Compare these invoices and find discrepancies")

        Returns:
            dict with: answer, steps (list of agent actions), tool_calls_count
        """
        logger.info(f"Agent task: {task}")

        steps = []
        final_answer = ""

        try:
            result = self._agent.invoke(
                {"messages": [HumanMessage(content=task)]},
                config={"recursion_limit": MAX_AGENT_STEPS},
            )

            messages = result.get("messages", [])

            for msg in messages:
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tc in msg.tool_calls:
                        steps.append({
                            "type": "tool_call",
                            "tool": tc["name"],
                            "input": tc["args"],
                        })
                elif hasattr(msg, "name") and msg.name:
                    steps.append({
                        "type": "tool_result",
                        "tool": msg.name,
                        "output": msg.content[:500] if len(msg.content) > 500 else msg.content,
                    })

            # The last AI message is the final answer
            for msg in reversed(messages):
                if isinstance(msg, AIMessage) and not msg.tool_calls:
                    final_answer = msg.content
                    break

        except Exception as e:
            logger.error(f"Agent error: {e}")
            final_answer = f"Agent encountered an error: {str(e)}"
            steps.append({"type": "error", "message": str(e)})

        tool_calls = sum(1 for s in steps if s["type"] == "tool_call")
        logger.info(f"Agent completed: {tool_calls} tool calls, {len(final_answer)} char answer")

        return {
            "answer": final_answer,
            "steps": steps,
            "tool_calls_count": tool_calls,
        }

    def run_stream(self, task: str):
        """
        Stream agent execution step by step. Yields each step as it happens.
        Used by the Streamlit UI to show real-time agent thinking.
        """
        logger.info(f"Agent streaming task: {task}")

        try:
            for chunk in self._agent.stream(
                {"messages": [HumanMessage(content=task)]},
                config={"recursion_limit": MAX_AGENT_STEPS},
                stream_mode="updates",
            ):
                for node_name, node_data in chunk.items():
                    messages = node_data.get("messages", [])
                    for msg in messages:
                        if hasattr(msg, "tool_calls") and msg.tool_calls:
                            for tc in msg.tool_calls:
                                yield {
                                    "type": "thinking",
                                    "content": f"Using tool: **{tc['name']}**\nInput: {tc['args']}",
                                }
                        elif hasattr(msg, "name") and msg.name:
                            content = msg.content
                            if len(content) > 300:
                                content = content[:300] + "..."
                            yield {
                                "type": "tool_result",
                                "tool": msg.name,
                                "content": content,
                            }
                        elif isinstance(msg, AIMessage) and not getattr(msg, "tool_calls", None):
                            yield {
                                "type": "answer",
                                "content": msg.content,
                            }
        except Exception as e:
            yield {
                "type": "error",
                "content": f"Agent error: {str(e)}",
            }

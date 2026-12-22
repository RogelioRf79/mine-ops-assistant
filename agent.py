"""Mine Ops Assistant: gpt-4.1-mini + file search (reports) + Python calculation tools.

Usage:  python agent.py "your question"     (or no argument for a prompt loop)
Sign in first with `az login`. No keys are used.
"""
import sys
from contextlib import contextmanager
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import FileSearchTool, FunctionTool, PromptAgentDefinition
from azure.identity import DefaultAzureCredential
from openai.types.responses.response_input_param import FunctionCallOutput

import tools

ENDPOINT = "https://mine-ops-poc.services.ai.azure.com/api/projects/mine-ops-poc"
MODEL = "gpt-4.1-mini"
INDEX_NAME = "index_mineops_reports"
AGENT_NAME = "mine-ops-assistant-tools"
INSTRUCTIONS = (Path(__file__).parent / "instructions.txt").read_text(encoding="utf-8")


def ask(openai, question):
    """Returns (answer text, list of tools used)."""
    used = []
    conv = openai.conversations.create()
    response = openai.responses.create(input=question, conversation=conv.id)
    for _ in range(6):  # a few tool rounds at most
        used += ["file_search" for i in response.output if i.type == "file_search_call"]
        calls = [i for i in response.output if i.type == "function_call"]
        if not calls:
            break
        outputs = []
        for c in calls:
            used.append(f"{c.name}({c.arguments})")
            outputs.append(FunctionCallOutput(
                type="function_call_output", call_id=c.call_id,
                output=tools.call(c.name, c.arguments)))
        response = openai.responses.create(input=outputs, conversation=conv.id)
    openai.conversations.delete(conversation_id=conv.id)
    texts = [c.text for i in response.output if i.type == "message"
             for c in i.content if c.type == "output_text"]
    return (texts[0] if texts else response.output_text), used  # first message only: later ones were repeats, offers or template scraps


@contextmanager
def agent_session():
    """Creates a temporary agent version, yields ask(question), deletes the version after."""
    with AIProjectClient(endpoint=ENDPOINT, credential=DefaultAzureCredential()) as project:
        with project.get_openai_client() as lookup:
            store = next(v for v in lookup.vector_stores.list() if v.name == INDEX_NAME)
        function_tools = [
            FunctionTool(name=t["name"], description=t["description"],
                         parameters=t["parameters"], strict=False)
            for t in tools.TOOLS
        ]
        agent = project.agents.create_version(
            agent_name=AGENT_NAME,
            definition=PromptAgentDefinition(
                model=MODEL,
                instructions=INSTRUCTIONS,
                temperature=0.0,  # same question, same answer: needed to compare runs
                tools=[FileSearchTool(vector_store_ids=[store.id]), *function_tools],
            ),
        )
        try:
            with project.get_openai_client(agent_name=agent.name) as openai:
                yield lambda q: ask(openai, q)
        finally:
            project.agents.delete_version(agent_name=agent.name, agent_version=agent.version)


if __name__ == "__main__":
    with agent_session() as ask_agent:
        def show(q):
            text, used = ask_agent(q)
            for u in used:
                print("  [" + u + "]")
            print(text)
        if sys.argv[1:]:
            show(" ".join(sys.argv[1:]))
        else:
            while q := input("\nQuestion (blank to quit): ").strip():
                show(q)

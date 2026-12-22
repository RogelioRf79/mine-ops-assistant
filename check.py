"""Connection check: signs in with your az login and lists the project's vector stores."""
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

ENDPOINT = "https://mine-ops-poc.services.ai.azure.com/api/projects/mine-ops-poc"

project = AIProjectClient(endpoint=ENDPOINT, credential=DefaultAzureCredential())
openai = project.get_openai_client()
for vs in openai.vector_stores.list():
    print(vs.id, "|", vs.name, "|", vs.file_counts.completed, "files")

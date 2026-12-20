# Langflow workspace

This folder is mounted into the Langflow container at `/workspace`, like the `workspace`
folder in the Wazuh SIEM Agent project. Files here can be used in Langflow flows (for example
with the *File* or *Directory* component) while experimenting in the editor.

Docker Compose also mounts, read-only:

| Inside Langflow | From the project | Content |
|---|---|---|
| `/workspace/samples` | `ai-service/samples` | synthetic test documents (no real data) |
| `/workspace/knowledge_base` | `ai-service/knowledge_base` | admission rules, institutions, grade and language rules |
| `/workspace/flows` | `ai-service/langflow` | the flow *DocVerify LLM step* as JSON |

The flow used by the application is imported automatically by the ai-service on start-up.
To import it by hand: Langflow → *New Flow* → *Import* → choose
`ai-service/langflow/docverify-llm-flow.json`.

Put your own experiment files (prompt variants, test inputs) in this folder.

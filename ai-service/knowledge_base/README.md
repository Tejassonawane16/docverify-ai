# Knowledge base

The rules DocVerify AI checks documents against. Every file is split into chunks, embedded
and stored in the Qdrant vector database (see `docs/rag-architecture.md`). Each answer of the
AI cites the file, section and version it used.

All content is **demonstration data** for the fictional "DocVerify Demo University". It is not
an official source of admission rules or institution status.

| File | Content |
|---|---|
| `admission-rules.md` | Requirements of the MSc Data Science programme |
| `recognised-institutions.md` | Recognised and not recognised institutions |
| `grade-conversion.md` | Modified Bavarian Formula and grade scales per country |
| `language-requirements.md` | Accepted English tests, minimum scores, validity |
| `document-templates.md` | What genuine documents contain and signs of manipulation |
| `policy.json` | The same thresholds in machine-readable form, used by the rule checks in code |

Each Markdown file starts with a header (`id`, `title`, `version`, `category`, `updated`).
Admins can upload new or changed files on the Knowledge base page; the old chunks are replaced.

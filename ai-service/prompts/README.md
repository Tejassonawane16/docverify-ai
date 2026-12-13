# Prompt templates

Prompts are stored as versioned files instead of being hard-coded. The active version is
chosen with the `PROMPT_VERSION` setting (default `v1`) and is saved with every verification
result, so each result can be traced back to the exact prompt that produced it.

| File | Task | Output |
|---|---|---|
| `classify.md` | Decide the document type | `{doc_type, confidence, reason}` |
| `extract.md` | Extract fields with the text they came from | `{fields: {name: {value, evidence}}}` |
| `verify.md` | Check the document against retrieved knowledge-base sources | `{checks[], suspicious_signs[], decision, confidence}` |
| `report.md` | Write the explanation for the reviewer | `{summary}` |

Each file has a `# system` and a `# user` section. `{{name}}` placeholders are filled in by
`app/prompts.py`.

## Guardrails against hallucination

1. Structured JSON output only (JSON mode in Ollama/OpenAI), validated with Pydantic; one retry on invalid output.
2. Document text is wrapped in `<document>` tags and treated as data, never as instructions (prompt-injection defence).
3. Every extracted value needs `evidence`, a short quote from the document. Values whose evidence is not found in the extracted text are set to `null` by the code.
4. The model may only cite the numbered sources it was given (`S1`, `S2`, ...). Unknown citations are removed; a check without a valid source is marked unsupported.
5. Calculations (grade conversion, dates, score thresholds) are done in code, not by the model. The model cannot turn a failed rule check into a pass.
6. "Not enough evidence" is always allowed; below the confidence threshold, or with no sources, the result is never Verified.

To create a new version, copy the folder (for example `v1` to `v2`), change the prompts and set `PROMPT_VERSION=v2`.

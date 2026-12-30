# Sprint 6 – Final documentation and video (Phase 5)

**Dates:** 21 – 31 December 2026  
**Sprint goal:** Hand over a documented, deployable system and present it in a recorded video.

## Sprint backlog

| Task | Result |
|---|---|
| Final README: architecture, ER and RAG diagrams, API docs, CI/CD, setup and deployment | [README](../../README.md) |
| API documentation generated from the OpenAPI schemas | [docs/api.md](../api.md), `scripts/gen_api_docs.py` |
| Continuous delivery: release workflow publishing images to ghcr.io; production compose override | `.github/workflows/release.yml`, `docker-compose.prod.yml` |
| Final project report (introduction, requirements, design, implementation, AI, evaluation, reflection with ethics and limits, contributions) | [DocVerify_AI_Final_Report.pdf](../DocVerify_AI_Final_Report.pdf) |
| Video (10–15 min): vision, live demo, architecture, CI/CD and RAG, evaluation, lessons | script in [video-script.md](../video-script.md); link in the README |

## Sprint review

- All 22 user stories reviewed: 20 implemented, US-16 (PDF export) and US-22 (email) moved to future work.
- README restructured as the technical documentation of the whole project; diagrams in Mermaid so they render on GitHub.
- The final report summarises Phases 1–5, the evaluation and an ethics section based on the EU AI Act and GDPR Art. 22.

## Retrospective

- **Went well:** documentation written from the real system (screenshots, generated API docs, measured numbers).
- **To improve:** documentation should grow with each sprint instead of at the end; the participant usability test should have been planned earlier.

# Source documents and precedence

Files in `docs/source/` are the governing inputs. They are not modified by the pipeline.

| File | Role |
|------|------|
| `Kiro_Master_prompt.md` | Project owner's top-level instruction |
| `Kiro_Prompt.md` | **Current implementation scope. Takes precedence over `project_brief.extracted.md` wherever they conflict.** |
| `project_brief.docx`, `project_brief.extracted.md` | Long-term vision. Preserved as DEFERRED in `FUTURE_RESEARCH_ROADMAP.md`. Not current scope. |
| `Semlitz.pptx`, `Semlitz.extracted.md` | Talk deck and its extracted text. Every schematic slide is ILLUSTRATIVE and presents no result. |

The prompt files name the deck `TrialShift_AI_Semlitz_10_Minute_v6.pptx`. The file in the repository is `Semlitz.pptx`.

Where the brief proposes more than the current scope (for example six objectives, an 11-page platform, graph neural networks, an LLM copilot), the items are not part of REQUIRED work. They are tracked in `FUTURE_RESEARCH_ROADMAP.md` as DEFERRED.

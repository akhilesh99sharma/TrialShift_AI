---
inclusion: always
---

# Scope boundaries

Precedence: `docs/source/Kiro_Prompt.md` (current scope) over `docs/source/project_brief.extracted.md` (long-term vision). `Kiro_Master_prompt.md` is the owner's top-level instruction. Do not modify `docs/source/`.

## In scope (REQUIRED)
- M0 to M4: audit and verified sources, climate-gap baseline, yield-prediction baseline benchmark, budget-aware trial prioritization, integrated exports and documentation.
- Objectives: WHERE (climate gap), WHAT (leakage-safe G x E prediction benchmark), WHAT NEXT (budget-constrained trial allocation with matched baselines and retrospective validation).
- U.S. maize, at most two emissions pathways, one 20-year mid-century period.

## Optional
- M5 static Showcase (Vite + React + TypeScript, precomputed exports only, no backend).
- Genotype-aware or uncertainty-aware allocation extension.

## Deferred (see `FUTURE_RESEARCH_ROADMAP.md`)
Foundation models, causal discovery, graph neural networks, LLM evidence assistants, exhaustive deep learning, multi-crop and global analysis, detailed enterprise economics, live commercial software. No REQUIRED item may depend on or reference these. Also excluded: enterprise authentication, customer integrations, real-time APIs, AI agents, live recommender service.

## Decision gates (stop and ask the Project_Owner)
Paid services; restricted or registration-gated data; destructive actions; external publication, public deployment or any push to a remote; consequential scientific assumptions not in `configs/`; scope expansion (new scenario, source, task or Decision_Unit) or more than 25% compute increase. Use `DecisionGate.halt`, record in `docs/decision_log.md`, never treat silence as approval, ask at most 3 questions per request, and continue work that does not depend on the gate.

## Privacy and IP
- Private and local by default. Git has no remote. No push, deployment, open-source license selection, model release or code publication without explicit owner authorization and COMPLETED Cornell IP and data review.
- Publication does not make code, data, weights or inventions commercially reusable.
- Static deployment configuration may be prepared but is never executed.

## Effort
Planning envelope: 64 to 120 active hours for research and 5 to 12 for the Showcase. Record actual hours. From 96 research hours (or 9.6 Showcase hours) add an overrun-risk statement to each Milestone_Report.

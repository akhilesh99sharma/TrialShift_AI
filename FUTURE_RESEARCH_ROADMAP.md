# Future Research Roadmap

**Every item in this file is DEFERRED.** None is part of the fellowship scope (milestones M0 to M4, target May 2027). No REQUIRED work item in `docs/TASK_TRACKER.md` references or depends on anything below. Nothing here is implemented, and nothing here is a finding.

This file preserves the long-term vision from `docs/source/project_brief.extracted.md` and the "long-term vision" slides of the talk deck (`docs/source/Semlitz.extracted.md`, slides 11 and 14). Current scope is defined by `docs/source/Kiro_Prompt.md`, which takes precedence.

Adopting any item requires a written proposal to the Project_Owner as a Decision_Gate, recorded approval in `docs/decision_log.md`, and, for anything involving release, deployment, commercialization or transfer of materials, explicit authorization and a COMPLETED Cornell IP and data review (see `docs/IP_REGISTER.md`). Future commercial development is kept separate from the fellowship scope. The deck states that future development is subject to feasibility, validation, permissions and applicable IP rights.

Summary:

| # | Item | Status |
|---|------|--------|
| 1 | Advanced scientific AI models: genomic foundation models | DEFERRED |
| 2 | Causal discovery and biological hypothesis generation | DEFERRED |
| 3 | Graph neural networks and knowledge graph | DEFERRED |
| 4 | LLM evidence assistants and research copilot | DEFERRED |
| 5 | Exhaustive deep learning (multimodal architectures) | DEFERRED |
| 6 | Uncertainty, active learning and advanced experimental design | DEFERRED |
| 7 | Multi-crop and global expansion | DEFERRED |
| 8 | Detailed enterprise economics and integrated economic intelligence | DEFERRED |
| 9 | Live commercial software and 11-page interactive platform | DEFERRED |
| 10 | Broader data, climate and trait coverage | DEFERRED |
| 11 | Six-objective integrated framework and publication ambition | DEFERRED |

## 1. Genomic foundation models (DEFERRED)
- Evaluate pretrained genomic representation models as embeddings for maize markers: representing high-dimensional markers, transfer learning, genetic similarity, prediction with limited labels.
- Before any use, verify: compatibility with available markers, species and reference-genome compatibility, training-data overlap, licensing and generalization benefit.
- Do not train a foundation model from scratch unless data scale, compute and scientific justification support it.

## 2. Causal discovery and hypothesis generation (DEFERRED)
- Causal discovery for genotype, environment and stress relationships.
- Optional assistant that detects a model pattern, retrieves literature, proposes plausible biological explanations and suggests experiments that distinguish hypotheses. Outputs are labeled hypotheses, never discoveries.
- Rule that carries over: no claim that a specific gene causes tolerance from model feature importance alone.

## 3. Graph neural networks and knowledge graph (DEFERRED)
- Prediction graph: nodes for hybrids, trial environments, regions and stress categories; edges for hybrid-in-environment observations, genetic similarity and environmental similarity; features from markers, yields, soil, weather and management.
- Candidate architectures: GraphSAGE, graph attention networks, heterogeneous GNNs, graph collaborative prediction, temporal graph models where justified.
- Must prevent leakage of held-out yield observations through edges or node features, and be compared against simpler genomic and environmental models.
- Separate knowledge graph linking publications, genomic regions, markers, traits, stress conditions, hybrids, environments, phenotypes and proposed experiments, only where source data justify the links. It serves retrieval and explanation and differs from the prediction GNN.

## 4. LLM evidence assistants (DEFERRED)
- Retrieval-augmented, literature-grounded research assistant over verified project data, model outputs, documentation and peer-reviewed literature (preprints identified).
- Structured literature database: title, DOI, authors, year, findings, crop, stress condition, methodology, mechanisms, evidence quality.
- Tool-using design with controlled functions (for example regional climate summary, scenario comparison, trial coverage, hybrid evidence, prediction comparison, uncertainty explanation, experiment recommendation, budget-strategy comparison, evidence retrieval). The model must not compute scientific predictions from memory.
- Must separate observed data, model prediction, climate projection, simulated experiment, literature evidence, model interpretation and hypothesis.
- Evaluate citation accuracy, factuality, numerical faithfulness, uncertainty explanations, detection of insufficient evidence, relevance and consistency. A chatbot interface is not scientific validation. A chatbot alone is not novelty (prior art includes BeanGPT, to verify).

## 5. Exhaustive deep learning (DEFERRED)
- Multimodal fusion of genomic embeddings, environmental time-series encoders, soil encoders and management features; cross-attention fusion.
- Candidate models: MLP fusion, temporal convolutional networks, time-series transformers, cross-attention, hybrid genomic-environmental networks, attention-based architectures such as GE-BiFormer (to verify), standard MLPs, CatBoost and other boosting variants beyond the baseline set.
- Preserve seasonal timing in environmental sequences rather than collapsing to averages.
- Worthwhile only if there is a measurable advantage over scientifically credible baselines (GBLUP, reaction norms, regularized regression, mixed models, random forest, boosting).

## 6. Uncertainty, active learning and advanced experimental design (DEFERRED)
- Uncertainty sources: sparse hybrid-environment combinations, out-of-distribution environments, climate-model disagreement, model instability, missing soil or management data, unseen genetic material.
- Techniques: deep ensembles, bootstrap, Bayesian models, quantile prediction, conformal prediction extensions, ensemble disagreement, distance-based out-of-distribution detection.
- Experimental design: active learning, Bayesian experimental design, expected information gain, uncertainty sampling, diversity-aware and submodular selection, integer programming, multi-objective optimization, OR-Tools, expected improvement in breeding decisions.
- Recommendation dimensions: where, what, under which conditions (heat, drought, compound stress, irrigated versus rainfed) and how much to test.
- Evaluation ideas: selection regret, information gained per trial, performance versus budget, robustness across scenarios.
- Related OPTIONAL item inside scope: the genotype-aware allocation extension (see tracker).

## 7. Multi-crop and global expansion (DEFERRED)
- Extend to additional crops and regions and validate transferability to new environments.
- Future cropping patterns and land-use change treated as scenario assumptions, not known outcomes.
- Acknowledge that for environments that become unsuitable for maize, other adaptation responses may be more appropriate.

## 8. Enterprise economics (DEFERRED)
- Integrate operational costs, financial risk and R&D portfolio decisions; production value weighting where reliable.
- Rules that carry over: no fabricated ROI, dollar savings or market-size claims; costs are labeled hypothetical unless observed; industry cost data and practitioner feedback only with permission and research approvals.

## 9. Live commercial software and interactive platform (DEFERRED)
- Public decision-support platform ("TrialShift AI: Climate-Ready Breeding Intelligence") with a Next.js, React, TypeScript, Tailwind stack and mapping and charting libraries to evaluate (MapLibre, deck.gl, Plotly or ECharts).
- Candidate pages from the brief: Research Overview, Climate Explorer, Trial Network Explorer, Future Climate Gap Analyzer, Maize Variety Intelligence, AI Prediction Studio, What-If Simulator, Experiment Recommendation Engine, R&D Budget Optimizer, AI Research Copilot, Methods Evidence and Uncertainty.
- Candidate backend and storage: FastAPI, PyTorch, PyTorch Geometric, xarray, geopandas, rasterio, DuckDB, Zarr or NetCDF, PostgreSQL/PostGIS, model registries; separation of heavy pipelines, validated inference, visualization and optional LLM services; static hosting plus a separate API only when needed.
- Out of scope now: enterprise authentication, customer integrations, real-time APIs, AI agents, live recommender service, customer-specific data, prospective industry validation, public deployment.
- The in-scope OPTIONAL M5 static showcase is separate from this item.

## 10. Broader data, climate and trait coverage (DEFERRED)
- Additional weather products (gridMET, ERA5-Land), NASA NEX-GDDP-CMIP6, additional periods (for example 2030s and 2050s), more than two pathways, more climate models for projection uncertainty.
- Additional variables: flowering-stage heat exposure, heatwave duration, relative humidity, evaporative demand, reference evapotranspiration, climatic water deficit, compound heat and drought indicators, soil properties (texture, pH, organic matter, water-holding capacity, drainage, depth, gSSURGO), irrigation, planting date, flowering and maturity, crop-stage-specific exposure.
- Cropland Data Layer and production value for weighting; stress-specific holdouts and stress-response phenotypes; yield stability, genotype-by-environment interaction visualization, genomic similarity heatmaps and embeddings.
- Environmental clustering, UMAP and out-of-distribution detection beyond the primary distance metric (explanatory only).

## 11. Integrated six-objective framework and publication (DEFERRED)
- The brief organizes work into six objectives (trial intelligence, environmental representativeness, climate-aware prediction, uncertainty and research-gap identification, experimental design and optimization, interactive platform). Current scope covers a reduced form of the first, second, third and fifth.
- Possible publication targets (decided after meaningful results exist; manuscript with results is not generated now): contributions on climate representativeness, improved genotype-environment prediction under distribution shift, genetic and environmental insights, intelligent experimental recommendations, decision-level validation and an integrated platform.
- Closest prior art to compare against (all citations to verify against primary sources): Challinor et al. (2016); Kusmec and Schnable (2024); Grover et al. (2026) on climate-relevant testing networks for pickling cucumbers; Colmant et al. (2026); G2F competition publications; GE-BiFormer (2026); BeanGPT (2026). Novelty must be assessed against these, not assumed from integration or from changing the crop.
- Required-style output: a structured literature review (title, authors, year, venue, DOI, question, scope, dataset, algorithms, evaluation, findings, limitations, relevance, improvement to test) and a novelty and benchmarking matrix.

## Principles retained for any future work
- Real algorithms and validated data, not hardcoded rankings or invented metrics.
- Report negative results; revise claims if advanced methods do not beat simpler ones.
- Respect data confidentiality and genotype distribution permissions; public displays use aggregated or derived results.

// Planner state (design C15/C16, task 5.2, Requirement 4.2).
// URL state: ?scenario=, ?cost=, ?budget= and ?tab= in the hash query. With no query the view is DEFAULT_PLAN
// (ssp245, medium, budget 20). Each view state has one PlanKey and one PlanResult, built through keyed.ts
// (matchedAdapter and selectionAdapter) and resolvePlan. Count mode is unchanged (task 5.9 owns its wording).
import { useCallback, useEffect, useMemo, useState } from "react";
import { distinct } from "../../data/csv";
import { matchedAdapter, selectionAdapter } from "../../data/keyed";
import type { Manifest } from "../../data/loadExport";
import { readHashParam, useHashTab, withHashParam } from "../../ui";
import { DEFAULT_PLAN, resolvePlan, type PlanKey, type PlanResolution } from "./plan";

type Row = Record<string, string>;
export interface CostOption {
  name: string;
  value: number;
  label: string;
}

/** One hash-query parameter as state. Changing it rewrites the hash in place and follows manual hash changes. */
function useHashParam(name: string): [string | null, (v: string) => void] {
  const [value, setValue] = useState<string | null>(() => readHashParam(name));
  useEffect(() => {
    const onHash = () => setValue(readHashParam(name));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [name]);
  const set = useCallback(
    (v: string) => {
      setValue(v);
      const next = withHashParam(window.location.hash, name, v);
      if (next !== window.location.hash) {
        window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}${next}`);
      }
    },
    [name],
  );
  return [value, set];
}

export interface PlannerInputs {
  tabIds: readonly string[];
  /** coverage_vs_budget_table rows, empty until loaded. */
  covRows: Row[];
  matchedRows: Row[] | null;
  selectionRows: Row[] | null;
  manifest: Manifest | null;
  assumptions: unknown;
}

export function usePlanner(inp: PlannerInputs) {
  const { covRows, tabIds } = inp;
  const [tab, setTab] = useHashTab(tabIds);
  const [scenarioParam, setScenario] = useHashParam("scenario");
  const [costParam, setCost] = useHashParam("cost");
  const [budgetParam, setBudgetParam] = useHashParam("budget");

  const pathways = distinct(covRows, "pathway");
  const costs = useMemo<CostOption[]>(() => {
    const seen = new Map<string, CostOption>();
    for (const r of covRows) {
      const v = Number(r.cost_value);
      if (!seen.has(r.cost_assumption) && Number.isFinite(v)) seen.set(r.cost_assumption, { name: r.cost_assumption, value: v, label: r.cost_label });
    }
    return [...seen.values()].sort((a, b) => a.value - b.value);
  }, [covRows]);
  const budgets = useMemo(
    () => [...new Set(covRows.map((r) => Number(r.budget)).filter(Number.isFinite))].sort((a, b) => a - b),
    [covRows],
  );

  const wantPathway = scenarioParam ?? DEFAULT_PLAN.pathway;
  const activePathway = pathways.includes(wantPathway) ? wantPathway : (pathways[0] ?? "");
  const wantCost = costParam ?? DEFAULT_PLAN.cost;
  const userCost = costs.find((c) => c.name === wantCost) ?? costs[Math.floor(costs.length / 2)];
  const wantBudget = budgetParam !== null && Number.isFinite(Number(budgetParam)) ? Number(budgetParam) : DEFAULT_PLAN.budget;
  const userIdx = budgets.includes(wantBudget) ? budgets.indexOf(wantBudget) : Math.min(1, budgets.length - 1);

  // Budget view only: one pathway, one cost assumption and one budget, so the first view is DEFAULT_PLAN.
  // Count mode is not offered while no validated equal-cost export exists (Requirement 5.1).
  const activeCost = userCost;
  const idx = userIdx;
  const budget = budgets[idx];
  const ready = covRows.length > 0 && !!activeCost && budget !== undefined && activePathway !== "";

  // One PlanKey and one PlanResult per view state.
  const planKey = useMemo<PlanKey | null>(
    () => (ready && activeCost ? { pathway: activePathway, cost: activeCost.name, level: budget, mode: "budget" } : null),
    [ready, activePathway, activeCost, budget],
  );
  const resolution = useMemo<PlanResolution | null>(() => {
    if (!planKey || !inp.matchedRows || !inp.selectionRows || !inp.manifest) return null;
    try {
      const matched = matchedAdapter(inp.matchedRows, inp.manifest, inp.assumptions);
      const selection = selectionAdapter(inp.selectionRows, inp.manifest, inp.assumptions);
      return resolvePlan({ manifest: inp.manifest, matched, selection }, planKey);
    } catch {
      return null;
    }
  }, [planKey, inp.matchedRows, inp.selectionRows, inp.manifest, inp.assumptions]);

  return {
    tab,
    setTab,
    pathways,
    costs,
    budgets,
    activePathway,
    activeCost,
    idx,
    budget,
    ready,
    setPathway: setScenario,
    setCost,
    setBudgetIdx: (i: number) => {
      if (budgets[i] !== undefined) setBudgetParam(String(budgets[i]));
    },
    planKey,
    resolution,
  };
}

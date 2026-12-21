// Populations per benchmark partition (Requirement 8). `full` is the whole holdout from split_metadata.json;
// `evaluated` is the previously observed hybrids the models were scored on, from metrics.csv.
// No value is typed in here; every number comes from an export.
import { num } from "../../data/csv";
import type { SplitMeta } from "./data";

export interface Population {
  plots: number;
  hybrids: number;
  envs: number;
}
export interface TaskPopulations {
  full: Population;
  evaluated: Population;
}
export interface NotEvaluated {
  status: "not_evaluated";
  reason: string;
}
type Row = Record<string, string>;

export const TASK_LABEL: Record<string, string> = { primary: "Across years", future_like: "2023 only" };

const notEvaluated = (reason: string): NotEvaluated => ({ status: "not_evaluated", reason });

export function populations(split: SplitMeta, metrics: Row[], partition: string): TaskPopulations | NotEvaluated {
  const meta = split.partitions[partition];
  if (!meta) return notEvaluated(`No split metadata for partition ${partition}.`);
  const rows = metrics.filter((r) => r.partition === partition);
  if (rows.length === 0) return notEvaluated(`No metric rows for partition ${partition}.`);
  const key = (r: Row) => [num(r.n_test), num(r.n_test_hybrids), num(r.n_test_envs)];
  const first = key(rows[0]);
  if (first.some((v) => v === null)) return notEvaluated(`Evaluated counts are missing for partition ${partition}.`);
  if (rows.some((r) => key(r).some((v, i) => v !== first[i]))) {
    return notEvaluated(`Metric rows of partition ${partition} disagree on the evaluated counts.`);
  }
  return {
    full: { plots: meta.n_records.test, hybrids: meta.n_test_hybrids, envs: meta.n_groups.test },
    evaluated: { plots: first[0] as number, hybrids: first[1] as number, envs: first[2] as number },
  };
}

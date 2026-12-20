// UI kit barrel. Pages import from "../ui".
export { AppShell } from "./AppShell";
export { Hero, type HeroCta } from "./Hero";
export { StatCard } from "./StatCard";
export { SectionCard } from "./SectionCard";
export { InfoTip, Term } from "./InfoTip";
export { Glossary } from "./GlossarySection";
export { GLOSSARY, GLOSSARY_KEYS, isGlossaryKey, glossaryEntry, type GlossaryKey, type GlossaryEntry } from "./glossary";
export { StepFlow, type Step } from "./StepFlow";
export { Takeaway, FindingText } from "./Takeaway";
export { MapPanel, BASEMAP_ATTRIBUTION, type MapPanelProps, type MapScenario, type Shapes, type ShapeProps } from "./MapPanel";
export { ChartPanel, type ChartTable } from "./ChartPanel";
export { ProvenancePopover, ProvenanceBadgeContext } from "./ProvenancePopover";
export * from "./icons";
export { EvidenceBadge } from "../components/EvidenceBadge";
export { NotEvaluatedYet } from "../components/NotEvaluatedYet";

export { ScenarioFallback } from "./ScenarioFallback";
export { StaleShapesNote, STALE_SHAPES_NOTE, hasStaleShapesText } from "./StaleShapesNote";

// Visual system (task 18.2)
export { SectionHeader, SectionDivider } from "./SectionHeader";
export { FeatureGrid, IconChip, type FeatureItem } from "./FeatureGrid";
export { PhotoBanner, ImageHero, type ImageSpec } from "./PhotoBanner";
export { StatsBand, KeyFinding, type BandStat } from "./StatsBand";
export { Timeline, type TimelineItem } from "./Timeline";
export { Footer, AboutBlock } from "./Footer";
export { Skeleton } from "./Skeleton";
export { Tour } from "./tour/Tour";
export { startTour, TOUR_KEY } from "./tour/tourState";

// Professional redesign (M5d, task 20.2)
export { AppHeader } from "./AppHeader";
export { Container, Band, type BandTone } from "./Layout";
export { PageHero, type Crumb } from "./PageHero";
export { KpiStrip, KpiCard, type KpiItem } from "./KpiStrip";
export { Panel } from "./Panel";
export { StackedTable, type StackedColumn, type StackedRow } from "./StackedTable";
export { ProblemCard, ProblemCards } from "./ProblemCard";
export { HowWeKnow, type EvidencePoint } from "./HowWeKnow";
// Showcase refinement (M5e, task 22.1)
export { SectionTabs, useHashTab, readHashParam, withHashParam, type SectionTab } from "./SectionTabs";
// The M5c cartoon illustrations are no longer exported: pages use icons and photographs (Req 25.10).
export { Picture, imageCredit, imageSpecOf } from "./Picture";

// Page panels (task 18.4)
export { GradientFrame, ControlPanel, DarkBand, LimitationsPanel, IllustratedEmpty } from "./Panels";

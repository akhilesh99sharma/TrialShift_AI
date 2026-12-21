// Source entries for the Methods view (Requirement 15). Data only; the view is built in task 11.1.
// Each link must be listed in verifiedLinks.ts. A source whose link could not be verified sets `link: null`
// with `noLinkReason`, and the view shows "link not yet verified" without an anchor (Property 28).

export const SOURCE_IDS = ["genomes-to-fields", "daymet", "loca2", "usda-nass", "census"] as const;
export type SourceId = (typeof SOURCE_IDS)[number];

export interface SourceLink {
  readonly url: string;
  /** ISO date the link was verified. */
  readonly verifiedOn: string;
}

export interface SourceEntry {
  readonly id: SourceId;
  readonly name: string;
  /** Plain-language line for visitors. */
  readonly whatVisitorsLearn: string;
  /** How the project uses the source. */
  readonly detail: string;
  readonly link: SourceLink | null;
  /** Required when link is null. */
  readonly noLinkReason?: string;
}

export const SOURCES: readonly SourceEntry[] = [
  {
    id: "genomes-to-fields",
    name: "Genomes to Fields",
    whatVisitorsLearn: "Where corn varieties were tested and how much grain they produced.",
    detail:
      "Field-trial yields and trial locations from the Genomes to Fields maize genotype-by-environment " +
      "prediction competition data (2014 to 2024). They define the past trial conditions and the yields that models predict.",
    link: { url: "https://doi.org/10.25739/78mn-4394", verifiedOn: "2026-12-20" },
  },
  {
    id: "daymet",
    name: "Daymet",
    whatVisitorsLearn: "Past temperatures and rainfall at trial sites and in farming counties.",
    detail:
      "Daily maximum and minimum temperature and precipitation for 1995 to 2023 at trial locations and county " +
      "centroids, summarised by month. They describe the climate the trials experienced.",
    link: { url: "https://doi.org/10.3334/ORNLDAAC/2129", verifiedOn: "2026-12-20" },
  },
  {
    id: "loca2",
    name: "LOCA2",
    whatVisitorsLearn: "How temperature and rainfall could change from 2041 to 2060.",
    detail:
      "Downscaled climate projections for North America for the 2041 to 2060 period, used to describe the " +
      "future conditions in each county.",
    link: { url: "https://cirrus.ucsd.edu/~pierce/LOCA2/NAmer/", verifiedOn: "2026-12-20" },
  },
  {
    id: "usda-nass",
    name: "USDA NASS",
    whatVisitorsLearn: "How much corn each county grew, so major growing areas count more.",
    detail:
      "County corn production from the National Agricultural Statistics Service Quick Stats. It weights counties " +
      "so that major growing areas count more.",
    link: { url: "https://quickstats.nass.usda.gov/", verifiedOn: "2026-12-20" },
  },
  {
    id: "census",
    name: "U.S. Census Bureau",
    whatVisitorsLearn: "County boundaries for the map and a point to represent each county.",
    detail:
      "Cartographic boundary county shapes for the maps and Gazetteer county centroids as each county's " +
      "representative point.",
    link: {
      url: "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html",
      verifiedOn: "2026-12-20",
    },
  },
];

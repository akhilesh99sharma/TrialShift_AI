// Allow-list of verified external links for the Methods view source entries (Requirement 15.3, 15.4).
// A link may appear in sources.ts only if its url is listed here with a verification record.
// Never add a URL that was not fetched. Re-verify and update `verifiedOn` and `httpStatus` when a link changes.
export interface VerificationRecord {
  readonly url: string;
  /** ISO date (YYYY-MM-DD) of the check. */
  readonly verifiedOn: string;
  /** HTTP status returned by the check, after following redirects. */
  readonly httpStatus: number;
  /** How the check was made. */
  readonly method: string;
}

export const VERIFIED_LINKS: readonly VerificationRecord[] = [
  {
    // doi.org resolves to the CyVerse data commons record. Also registered at DataCite (api.datacite.org, 200).
    url: "https://doi.org/10.25739/78mn-4394",
    verifiedOn: "2026-12-20",
    httpStatus: 200,
    method: "GET doi.org with redirects; DataCite API 200",
  },
  {
    // doi.org redirects to earthdata.nasa.gov, which answers 403 to scripted clients (CloudFront bot block).
    // The DOI is verified through the DataCite registry: "Daymet: Daily Surface Weather Data on a 1-km Grid for
    // North America, Version 4 R1".
    url: "https://doi.org/10.3334/ORNLDAAC/2129",
    verifiedOn: "2026-12-20",
    httpStatus: 200,
    method: "DataCite API https://api.datacite.org/dois/10.3334/ornldaac/2129 (doi.org target returned 403 to curl)",
  },
  {
    // File server for the LOCA2 North America downscaled data.
    url: "https://cirrus.ucsd.edu/~pierce/LOCA2/NAmer/",
    verifiedOn: "2026-12-20",
    httpStatus: 200,
    method: "GET with redirects",
  },
  {
    url: "https://quickstats.nass.usda.gov/",
    verifiedOn: "2026-12-20",
    httpStatus: 200,
    method: "GET with redirects",
  },
  {
    url: "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html",
    verifiedOn: "2026-12-20",
    httpStatus: 200,
    method: "GET with redirects",
  },
];

### Sources

All data is from the Bureau of Safety and Environmental Enforcement (BSEE) Data Center, https://www.data.bsee.gov, downloaded 30 October 2026.

| Table | Source file | Grain | Coverage |
|---|---|---|---|
| production | OGOR-A delimited yearly files (`ogoraYYYYdelimit.zip`) | one row per well completion per month | January 1996 to June 2026 |
| lease_production | `ProductionRawData.zip` | one row per lease per month | 1947 to 2026 |
| dim_well | `BoreholeRawData.zip` | one row per borehole (12-digit API) | all Gulf boreholes |
| field_master, lease_field | Field Names Master List, Appendix B | lease to field | current |
| companies, lease_area_block | Company and Lease Area Block raw files | reference | current |

### Definitions

- **Completion**: a producing interval in a borehole, identified by the 12-digit API well number plus the operator's completion name. OGOR-A reports at this grain.
- **Borehole (API 12)**: the 10-digit well plus a 2-digit sidetrack code. **Well (API 10)**: all sidetracks of one surface well.
- **Field**: BSEE field name code, an area code plus block number (for example MC807 is Mississippi Canyon block 807). Field names in BSEE's system are these codes.
- **Unit agreement**: the BSEE unit agreement number on the completion's reported row. Completions outside a unit are grouped as "(no unit)".
- **Operator**: the operator number reported on the row for that month, labelled with the company's current sort name. Operator changes over time are therefore reflected month by month.
- **Units**: oil and water in barrels, gas in thousand cubic feet (mcf). BOE uses 6 mcf per barrel.
- **Injection**: OGOR-A reports one injection volume per completion-month without a unit on the BSEE layout page. This tool splits it by the completion's well status for that month: water injection (04) and water disposal (05) rows are shown as injected water in barrels, gas injection (03) rows as injected gas in mcf, and everything else as other injection. The unit assignment follows the OGOR-A form convention (liquids in barrels, gas in mcf) and has not been confirmed with BSEE.
- **Period total versus daily average**: the toggle above each chart switches between the volume for the month or year and that volume divided by the calendar days in the period. In the Ranking tab the daily average divides each row's total by the calendar days from its first to its last reported month within the selection.

### Field lookup (Fields tab, data/fields/field_lookup.csv)

One row per BSEE field code in the production record (1,389). Built by `oilview/build_field_lookup.py`.

- **Name**: the field nickname from BSEE's Deepwater Qualified Fields file where one exists (241 fields, all deepwater). Otherwise a name found by a web-research pass with its source URL (7 fields). Otherwise the BSEE block name, which is how shelf fields are known in the industry.
- **Operator**: the company reporting the largest share of the field's production in the latest 24 months of its record, lease by lease, from OGOR-A. Fields with no recent production fall back to the BSEE deepwater lease operator, then the all-time top OGOR-A operator. Where a public source names a different company it is shown as an alternative, not substituted, because the OGOR-A record is usually more recent than the source.
- **Checks**: 503 of the larger and deepwater fields were put through a web-research pass (Wikipedia, BOEM, operator sites, trade press) by six research agents; 232 were actually searched before the shared search budget ran out. Where both a BSEE nickname and an agent-found name exist they agree on 114 of 119. The OGOR-A operator agrees with the BSEE deepwater lease operator on 201 of 266 fields; most disagreements are corporate name variants or operator changes between the lease record and the production record, and are visible in the table.

### Caveats

- Operator-submitted data, not independently verified by BSEE. BSEE revises prior months; reload to pick up revisions.
- The current-year file (2026) covers January to June only.
- The lease-level file reports oil and condensate separately and gas as gas-well gas and oil-well gas. OGOR-A reports a single oil and a single gas volume per completion, so the two sources do not reconcile exactly by definition.
- **Interval code X01.** BSEE's OGOR-A PDF reports omit rows whose production interval code is X01; the delimited files include them and so does this database. Independent verification (data/verification/REPORT.md) found that PDF rows plus X01 rows reproduce the 2025 file totals exactly. X01 rows carry 0.04% of 2025 oil but 4.1 million bbl in 2010, almost all on lease G32306 (Mississippi Canyon 252) in April to July 2010. BSEE publishes no definition of X01 that we could find. The sidebar toggle "Exclude interval code X01 rows" removes them.
- Well-level data before 1996 exists only as PDF reports on the BSEE site and is not loaded.

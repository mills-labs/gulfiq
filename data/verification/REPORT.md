# Independent verification of BSEE production data in oilview.duckdb

Date of run: 2026-10-30. Verifier scripts are in this directory (verify_ogora.py, compare1.py, task34.py, pdfcheck.py, x01.py, g2010.py, t5.py).
Method: plain Python csv module for every raw-file figure. DuckDB was opened read-only and used only to read the database side of each comparison. The loader (ingest.py) was read but not run or reused.

## Overall result
| Task | Outcome |
|---|---|
| 1. OGOR-A per-year totals vs production table | MATCHED (all 31 years, all 6 figures) |
| 2. Month coverage vs prod_year/prod_month | MATCHED, no file holds months outside its year |
| 3. Cross-source OGOR-A vs lease file | Numbers reported. Differences are small, with one explained outlier (2010). Top-5 lease monthly check MATCHED exactly. |
| 4. mv_productiondata.txt row count | MATCHED (872,488 = 872,488) |
| 5. Spot check against BSEE PDF | DONE, MATCHED for 3 wells x 3 months, plus a full-file reconciliation that exposed one data-definition caveat (X01 rows) |

## Task 1. OGOR-A per-year totals: MATCHED
- 31 files read (ogora1996delimit.txt to ogora2025delimit.txt, plus ogoradelimit.txt, which holds 2026).
- Total rows across all files: 4,579,144. Database: SELECT count(*) FROM production = 4,579,144. Equal. The wc -l total also equals 4,579,144.
- Malformed rows (field count not 19): 0. Rows with non-integer oil/gas/water: 0. Rows with an invalid production_date: 0.
- Grouping was by the year in production_date. For each of the 31 years, row count, sum oil_bbl, sum gas_mcf, sum water_bbl and distinct api_well_number equal the database figure exactly. No year exists in only one source.

| Year | Rows | Oil (bbl) | Gas (mcf) | Water (bbl) | Distinct API12 |
|---|---|---|---|---|---|
| 1996 | 208,346 | 369,269,670 | 5,195,917,133 | 574,264,042 | 15,581 |
| 1997 | 209,696 | 411,930,827 | 5,260,586,560 | 584,593,754 | 15,902 |
| 1998 | 210,894 | 444,498,780 | 5,121,525,173 | 593,690,887 | 15,821 |
| 1999 | 209,426 | 495,339,750 | 5,066,308,789 | 623,936,897 | 15,772 |
| 2000 | 208,727 | 523,157,864 | 4,967,713,338 | 637,521,278 | 15,965 |
| 2001 | 208,808 | 558,938,912 | 5,071,861,393 | 633,440,946 | 16,044 |
| 2002 | 207,281 | 568,009,060 | 4,539,103,249 | 614,399,744 | 15,765 |
| 2003 | 204,237 | 561,560,868 | 4,445,395,755 | 648,746,328 | 15,622 |
| 2004 | 202,436 | 535,423,633 | 4,021,219,002 | 615,006,764 | 15,526 |
| 2005 | 200,556 | 466,967,259 | 3,169,173,384 | 489,318,472 | 15,337 |
| 2006 | 196,933 | 472,112,025 | 2,935,031,341 | 489,939,528 | 15,195 |
| 2007 | 191,753 | 468,038,728 | 2,823,886,250 | 595,239,703 | 14,931 |
| 2008 | 186,894 | 423,453,202 | 2,339,059,839 | 496,615,204 | 14,493 |
| 2009 | 175,190 | 570,347,818 | 2,459,593,465 | 524,426,249 | 13,782 |
| 2010 | 163,361 | 566,690,396 | 2,258,624,668 | 545,450,844 | 12,814 |
| 2011 | 152,064 | 481,879,616 | 1,833,224,597 | 551,823,531 | 12,036 |
| 2012 | 141,899 | 464,971,361 | 1,541,997,752 | 510,193,604 | 11,276 |
| 2013 | 133,597 | 459,210,700 | 1,334,157,685 | 519,812,062 | 10,727 |
| 2014 | 125,525 | 510,660,372 | 1,281,892,137 | 531,148,748 | 10,193 |
| 2015 | 119,594 | 553,176,545 | 1,311,872,963 | 537,701,175 | 9,628 |
| 2016 | 113,824 | 585,887,168 | 1,224,493,387 | 531,725,757 | 9,148 |
| 2017 | 109,646 | 613,928,401 | 1,081,654,154 | 504,692,859 | 8,780 |
| 2018 | 106,639 | 642,195,911 | 996,286,588 | 487,592,306 | 8,574 |
| 2019 | 104,173 | 693,122,693 | 1,037,501,310 | 476,712,624 | 8,368 |
| 2020 | 99,131 | 610,189,500 | 809,201,656 | 360,088,251 | 8,008 |
| 2021 | 87,721 | 623,253,081 | 794,746,976 | 357,672,901 | 7,572 |
| 2022 | 77,601 | 632,188,168 | 786,673,094 | 399,852,623 | 6,474 |
| 2023 | 74,985 | 680,848,955 | 752,057,991 | 426,847,673 | 5,992 |
| 2024 | 62,836 | 656,216,840 | 686,712,122 | 396,033,469 | 5,847 |
| 2025 | 58,052 | 710,965,735 | 758,827,655 | 407,635,637 | 4,847 |
| 2026 | 27,319 | 370,920,316 | 389,577,307 | 211,666,158 | 4,441 |

Observation, not a defect: distinct API12 falls from 5,847 (2024) to 4,847 (2025), while rows fall only from 62,836 to 58,052. Both sources agree, so this is a property of the source data. The cause was not investigated.

## Task 2. Month coverage: MATCHED
- Files 1996 to 2025 each contain exactly 12 months (YYYY01 to YYYY12), all within the nominal year.
- ogoradelimit.txt (the unnumbered file) contains only 202601 to 202606 (6 months, 27,319 rows). It is the 2026 file. Its name carries no year, so any year-from-filename logic would fail. The database derives year from production_date, which is correct.
- Database: prod_yyyymm agrees with prod_year and prod_month on every row (0 disagreements). The database 2024, 2025, 2026 month ranges are 1-12, 1-12, 1-6.
- 2026 data ends at June 2026 as of the 2026-10-30 download. This reflects BSEE reporting lag and is not a loader fault.

## Task 3. Cross-source comparison (informational)
Lease file = LEASE_OIL_PROD + LEASE_CONDN_PROD for oil, and LEASE_GWG_PROD + LEASE_OWG_PROD for gas. Percentage = (OGOR-A minus lease) / lease. Positive means OGOR-A is higher.

| Year | OGOR-A oil (bbl) | Lease oil+cond (bbl) | Diff | OGOR-A gas (mcf) | Lease gas (mcf) | Diff |
|---|---|---|---|---|---|---|
| 1996 | 369,269,670 | 369,230,716 | +0.01% | 5,195,917,133 | 5,195,793,786 | +0.00% |
| 1997 | 411,930,827 | 411,903,234 | +0.01% | 5,260,586,560 | 5,260,930,814 | -0.01% |
| 1998 | 444,498,780 | 444,478,575 | +0.00% | 5,121,525,173 | 5,121,496,406 | +0.00% |
| 1999 | 495,339,750 | 495,313,948 | +0.01% | 5,066,308,789 | 5,065,624,076 | +0.01% |
| 2000 | 523,157,864 | 523,134,853 | +0.00% | 4,967,713,338 | 4,967,641,798 | +0.00% |
| 2001 | 558,938,912 | 558,926,138 | +0.00% | 5,071,861,393 | 5,071,509,462 | +0.01% |
| 2002 | 568,009,060 | 568,004,127 | +0.00% | 4,539,103,249 | 4,536,578,491 | +0.06% |
| 2003 | 561,560,868 | 561,518,520 | +0.01% | 4,445,395,755 | 4,445,348,897 | +0.00% |
| 2004 | 535,423,633 | 535,350,054 | +0.01% | 4,021,219,002 | 4,020,996,596 | +0.01% |
| 2005 | 466,967,259 | 466,961,051 | +0.00% | 3,169,173,384 | 3,168,992,298 | +0.01% |
| 2006 | 472,112,025 | 472,107,645 | +0.00% | 2,935,031,341 | 2,934,645,746 | +0.01% |
| 2007 | 468,038,728 | 467,998,310 | +0.01% | 2,823,886,250 | 2,823,463,871 | +0.01% |
| 2008 | 423,453,202 | 423,442,449 | +0.00% | 2,339,059,839 | 2,338,688,699 | +0.02% |
| 2009 | 570,347,818 | 570,299,834 | +0.01% | 2,459,593,465 | 2,459,346,819 | +0.01% |
| 2010 | 566,690,396 | 562,566,073 | +0.73% | 2,258,624,668 | 2,256,418,857 | +0.10% |
| 2011 | 481,879,616 | 481,707,134 | +0.04% | 1,833,224,597 | 1,832,933,203 | +0.02% |
| 2012 | 464,971,361 | 464,758,060 | +0.05% | 1,541,997,752 | 1,541,647,823 | +0.02% |
| 2013 | 459,210,700 | 459,071,416 | +0.03% | 1,334,157,685 | 1,334,080,271 | +0.01% |
| 2014 | 510,660,372 | 510,658,480 | +0.00% | 1,281,892,137 | 1,281,890,621 | +0.00% |
| 2015 | 553,176,545 | 553,116,851 | +0.01% | 1,311,872,963 | 1,311,773,820 | +0.01% |
| 2016 | 585,887,168 | 585,153,506 | +0.13% | 1,224,493,387 | 1,223,025,936 | +0.12% |
| 2017 | 613,928,401 | 613,672,230 | +0.04% | 1,081,654,154 | 1,080,788,440 | +0.08% |
| 2018 | 642,195,911 | 642,084,815 | +0.02% | 996,286,588 | 996,129,859 | +0.02% |
| 2019 | 693,122,693 | 692,620,745 | +0.07% | 1,037,501,310 | 1,036,660,110 | +0.08% |
| 2020 | 610,189,500 | 610,047,549 | +0.02% | 809,201,656 | 809,079,022 | +0.02% |
| 2021 | 623,253,081 | 623,071,587 | +0.03% | 794,746,976 | 794,582,939 | +0.02% |
| 2022 | 632,188,168 | 632,001,428 | +0.03% | 786,673,094 | 786,497,929 | +0.02% |
| 2023 | 680,848,955 | 680,638,153 | +0.03% | 752,057,991 | 751,770,477 | +0.04% |
| 2024 | 656,216,840 | 656,083,164 | +0.02% | 686,712,122 | 686,496,769 | +0.03% |
| 2025 | 710,965,735 | 710,860,283 | +0.01% | 758,827,655 | 758,606,784 | +0.03% |

- All 30 years agree within 0.13% for oil and gas, except 2010 oil (+0.73%, 4,124,323 bbl).
- 2010 outlier: 4,112,708 bbl of the 2010 gap comes from lease G32306 (Mississippi Canyon block 252, operator BP Exploration & Production Inc). OGOR-A holds oil for April to July 2010 on completion "001", all with prod_interval_code X01 (478,958 + 1,472,500 + 1,425,000 + 736,250 bbl). The lease file has 4 rows for G32306 and no oil. The block and dates match the 2010 Deepwater Horizon incident. That link is an inference from block and dates and was not confirmed in a BSEE document. These volumes are not normal well production for analysis purposes. See the X01 caveat in Task 5.
- Top 5 leases by 2024 OGOR-A oil: G14658 (35,954,418 bbl), G15607 (23,095,039), G09982 (22,739,194), G26253 (22,377,372), G20082 (21,588,151). For all 5 leases and all 12 months, OGOR-A monthly oil equals lease-file LEASE_OIL_PROD + LEASE_CONDN_PROD exactly (60 of 60 comparisons, difference 0). In all 60 cases the database lease_production.oil_bbl already equals that figure and condensate_bbl is 0.

## Task 4. Lease file row count: MATCHED
- mv_productiondata.txt: 872,489 lines (CRLF endings, 872,489 CR characters), 1 header, 872,488 data rows by the csv module. Blank lines: 0. Rows with other than 10 fields: 0. Non-numeric values: 0.
- Database lease_production: 872,488 rows. Equal. All 872,488 (lease, year, month) keys are distinct in both sources.
- Total oil, condensate, gas-well gas, oil-well gas and water in the database equal the csv sums exactly (23,665,425,685 / 2,835,421,268 / 163,081,862,344 / 33,284,246,658 / 24,927,880,350). Per-year sums also match for every year.

## Task 5. Spot check against BSEE OGOR-A PDF: DONE, MATCHED
The PDF (https://www.data.bsee.gov/Production/Files/Production-A-2025.pdf, 3,848,938 bytes, last modified 2026-10-15) was cheap, so it was downloaded to /Users/john/Documents/_oilview/data/verification/pdf/ and converted with pdftotext. It was used only as text.

Three wells with the largest 2025 oil, three months each. PDF and database agree on oil and gas in all 9 cases:
| API12 | Month | Oil (bbl) | Gas (mcf) |
|---|---|---|---|
| 608174144500 | 202501 | 742,929 | 523,834 |
| 608174144500 | 202506 | 735,118 | 515,396 |
| 608174144500 | 202512 | 720,274 | 496,912 |
| 608114075100 | 202501 | 568,098 | 159,517 |
| 608114075100 | 202506 | 592,294 | 192,434 |
| 608114075100 | 202512 | 637,963 | 187,034 |
| 608174104600 | 202501 | 534,315 | 876,515 |
| 608174104600 | 202506 | 601,156 | 1,002,723 |
| 608174104600 | 202512 | 0 | 0 |

Full-file reconciliation (additional check, cheap once the text existed):
- The PDF contains 39,560 data rows for 2025. The 2025 csv has 58,052 rows. The PDF rows match the csv rows with prod_interval_code other than X01 (39,560 rows).
- The 18,492 csv rows with prod_interval_code = X01 are not in the PDF. Their sums are oil 253,599 bbl, gas 221,432 mcf, water 10,655 bbl, injection 0.
- PDF totals (including one row my parser missed and added by hand) plus the X01 sums equal the csv 2025 totals exactly for oil, gas and water.
- Therefore the database equals the raw csv, and the csv equals the PDF plus X01 rows.

## Caveat requiring a decision (not a loader error)
The published BSEE PDF omits all rows with prod_interval_code X01, but the delimited files include them and the database keeps them. X01 rows are present in every year sampled (database counts: 1996 21,859; 2005 26,553; 2010 33,608; 2015 39,653; 2020 33,627; 2024 20,753; 2025 18,492). Their oil volume is small in most years (2025: 253,599 bbl, 0.04% of OGOR-A oil) but 4,117,123 bbl in 2010 because of the MC 252 rows above. The BSEE ogorAFields page fetched during this check gave no definition for X01, so its meaning is unverified. The owner should decide whether to exclude X01 rows in analysis. Not changed.

## Limits
- The distinct-API figure was compared as exact string match on api_well_number, the same definition the database uses.
- Raw files were read as Latin-1; this does not affect numeric fields.
- Task 5 compared the PDF to the database for three wells. The wider reconciliation covered only 2025.
- The meaning of X01 and the Deepwater Horizon attribution are not confirmed by a BSEE document.

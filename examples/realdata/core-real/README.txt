Build a CoRE Lens-style data root from the REAL CoRE Stack tehsil data cached in the SEFT repository.

The SEFT repository (github.com/aaditeshwar/social-ecological-functional-types, commit a77407d) keeps
CoRE Stack's tehsil datasets for seven example tehsils under data/raw/: Baramati, Bhor and Daund
(Pune, Maharashtra; Bhima sub-basin of the Krishna) and Basantrai, Mahagama, Pathargama and
Sundarpahari (Godda, Jharkhand; Ganga basin). This script reads them with SEFT's own loader and writes

    <out>/mws/static/part-0.parquet       one row per micro-watershed
    <out>/mws/annual/part-0.parquet       one row per micro-watershed and agricultural year (2017-2024)
    <out>/mws/sub-annual/part-0.parquet   seasonal totals (kharif, rabi, zaid) as dated rows

What is real and what is not:
  - values are CoRE Stack's, as cached by SEFT on 1 Dec 2026;
  - column names follow examples/columns.json (first candidate; a prefixed candidate where several
    datasets share a field name, e.g. canal_n), which is what the code prompts listed. CoRE Lens's own
    build (cs-geodata) may name them differently: see CORE_LENS_ISSUES.md, I9;
  - delta_g is recomputed as precipitation - et - runoff (the source column has known errors);
  - sub-annual rows are seasonal totals, not fortnights, dated at mid-season (kharif 15 Aug of the
    year, rabi 15 Dec, zaid 15 Apr of the next year); there is no soil moisture;
  - rain_factor rescales precipitation to SEFT's district rainfall normal (Godda 1530 mm; Pune has none, so 1);
  - a micro-watershed that crosses a tehsil boundary appears in both tehsil files; it is kept once, under the first;
  - geometries are placeholders (a small square per micro-watershed), so spatial operations are meaningless;
  - village-level datasets (Antyodaya, facilities, census) are not included.

    python build_real_root.py --seft /path/to/seft --out /tmp/core-real

# InsightIQ planning risks and decisions

| Risk | Why it matters | Mitigation / decision |
|---|---|---|
| Scope exceeds a polished first release | Open-ended analytics and autonomy are hard to validate | Ship bounded question types, deterministic insights, and a small cleaning set first |
| Session-only privacy overclaim | Hosting platforms may retain infrastructure logs or transient memory | Verify host behavior; disclose application vs host retention accurately |
| Spreadsheet parser attack/resource use | Small compressed workbooks can expand or stress parsers | Size check before parsing, maintained libraries, graceful failures, boundary fixtures |
| False-positive quality findings | Statistical flags can be context-dependent | Label candidates, show rule and evidence, require approval for changes |
| Arbitrary NL execution | User text could become code/query injection | Allow-listed typed plans only; never execute generated Python or SQL |
| Quality score misinterpretation | One number cannot represent all dataset fitness | Explain components, weights, coverage, and limitations; avoid universal claims |
| Pandas/DuckDB/SQLite/ML overlap | Unneeded tools increase complexity and maintenance | Start with Pandas; defer DuckDB, SQLite, and scikit-learn until justified |
| Public demo resource/privacy limits | Host may not meet expected confidentiality or performance | Treat deployment as demo; test platform and publish precise limits |
| Excel semantics ambiguous | Formulas, hidden tabs, dates and duplicate headers affect results | Explicit worksheet and formula policy in data contract; test edge cases |
| Report claims exceed evidence | Polished output can make weak findings look authoritative | Generate from structured results and include methods/limitations |

## Decisions to revisit at milestone reviews

- Whether `.xls` support is supportable with the selected parser; otherwise reject it explicitly.
- Whether PDF report generation is worth its dependency and styling cost after a plain structured report is verified.
- Whether DuckDB offers a measured benefit within the 10 MiB contract.
- Which host provides acceptable session isolation and disclosure for the public demo.

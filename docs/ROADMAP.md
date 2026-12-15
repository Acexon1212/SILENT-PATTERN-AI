# Development checkpoints

| Checkpoint | Deliverable | Status |
|---|---|---|
| 1 | Register the 16 research candidates | COMPLETE |
| 2 | Initial public-source and licence triage | INITIAL PASS — recheck before integration |
| 3 | Core package, shared models and repository documentation | COMPLETE — foundation commit |
| 4 | Full source, licence, dependency and maintenance audit | PENDING |
| 5 | Candle integrity, closed-bar and no-look-ahead test suite | FOUNDATION ONLY |
| 6 | Independent real-market detector evaluation | PENDING |
| 7 | Cost-aware backtest and statistical validation harness | PENDING |
| 8 | Final algorithm/dependency selection | PENDING |
| 9 | Detector integrations and normalized evidence | PENDING |
| 10 | Unified ranking and risk-level logic | PENDING |
| 11 | Research application interface | PENDING |
| 12 | Full regression, security and documentation review | PENDING |

## Current gate

The initial code is infrastructure only. It does not yet detect patterns, generate trade signals, or establish profitability. The next engineering tasks are data-gap/session validation, detector interface contracts, and a deterministic event-driven test harness.

# Evidence sources and scope

Inspected 2026-12-09 via GitHub pull request records and diffs. No source repository was modified, no upstream harness was replayed. All six belong to one related verification effort; no sampling-based incidence claims.

| PR | Base SHA | Head SHA | Model status |
|---|---|---|---|
| [622](https://github.com/model-checking/verify-rust-std/pull/622) | 6503980d324f6b44bf372da0d1204920bfbf6f97 | 987d76cf28b9bfceb680cb21ba3074f20ae10504 | Finite mathematical inverse model and SMT boundary queries; original post condition is disabled under Kani |
| [623](https://github.com/model-checking/verify-rust-std/pull/623) | 6503980d324f6b44bf372da0d1204920bfbf6f97 | aa4b14529885d840cc4ee78d73d1c8d4b61b3d75 | Qualitative contrast only; constructor precondition assumption |
| [624](https://github.com/model-checking/verify-rust-std/pull/624) | 6503980d324f6b44bf372da0d1204920bfbf6f97 | 7092c8dbd747100d08fe33fc018e6205b9c07ea4 | Qualitative contrast only; author's solver timing, not measured here |
| [625](https://github.com/model-checking/verify-rust-std/pull/625) | 6503980d324f6b44bf372da0d1204920bfbf6f97 | b739b186aaf736c7857b5e96351791972149aba8 | Reduced Boolean clause model and SMT; no pointer provenance implementation |
| [626](https://github.com/model-checking/verify-rust-std/pull/626) | 82ab35800882d71a84b78049ea3f46f0ea66bf07 | 58d9e388f2d5eedf1689352c80558deeb62fec13 | Qualitative contrast only; independent metadata proof not performed |
| [627](https://github.com/model-checking/verify-rust-std/pull/627) | 6503980d324f6b44bf372da0d1204920bfbf6f97 | f4c677ce3794f4d8c7fa63f7c73a9236eeb8d6a5 | Reduced metadata-length model and SMT; no Rust UB semantics |


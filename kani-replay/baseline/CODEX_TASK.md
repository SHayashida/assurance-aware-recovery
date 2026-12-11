# Codex task: actual Kani replay and evidence-driven manuscript revision

## Mission / 目的
添付の `assurance_replay_handoff` パッケージを作業ディレクトリに展開して実行せよ。`paper.tex` の中心仮説（Theorem 4.1 の実務的含意）は「局所的な検証回復に対する包含極小候補だけを保持すると、独立した参照仕様に対する保証を回復する非極小候補を失う場合がある」。これを実際の Kani/CBMC によって検証する。仮説の支持を前提にしない。結果が否定的でも保存・報告する。既存の縮約モデルを Kani 実測に置き換えたり、モデル結果を実機結果として扱ったりしない。実行可能な限り、以下を実際に完遂し、計画書のみで終了しない。

## 0. 安全な作業境界・成果物
- 既存 `paper.tex`, `*.py`, `*.json`, `variants.csv`, `provenance.md` はベースラインとして保存し、SHA256 を記録。手元の未コミット変更を保護する。専用ブランチまたは独立した作業ディレクトリ `kani-replay/` を使用。公開 upstream に push・PR 作成しない。
- `kani-replay/{protocol,patches,logs,results,reference,tests}/` を設け、コード、差分、実行ログ、JSON/CSV、再現手順、実験記録を保存。データのハッシュ付き manifest を出力する。Linux x86_64 の隔離環境を推奨。macOS の場合は利用可能な Linux VM/container または Codex cloud 環境を使い、ホストを無断で変更しない。必要なネットワーク・権限が無ければ具体的なエラーを保存する。
- 縮約モデルの5スクリプトを再実行して回帰確認。実機データは `actual_replay.csv` 等の別ファイルにする。

## 1. P0: pinned upstream と実行環境（必須）
- Repo: `https://github.com/model-checking/verify-rust-std`。
- PR #622 base: `6503980d324f6b44bf372da0d1204920bfbf6f97`; head: `987d76cf28b9bfceb680cb21ba3074f20ae10504`。`git fetch origin refs/pull/622/head` 等で入手し、full SHA を検証。可能なら `git merge-base` と差分を確認し、head が base の子孫でなければ base に当該 PR 差分のみを適用した別 worktree を作り、正確な由来を記録する。`main` 最新で代用しない。
- PR 作者が報告した Kani `152c6a8c` / CBMC `6.10.0` を優先。Kani repository で prefix の full SHA を解決し、`tool_config/kani-version.toml` の upstream pin も別途確認する。両者が異なる場合は区別し、可能なら作者報告版を主実験、upstream pin を感度分析にする。Kani 側の pinned Rust nightly、依存関係、solver、OS、architecture、CBMC、build commands、環境変数、バイナリの version/hash を記録する。互換版に変更する場合は別実験と明記する。
- base の `scripts/run-kani.sh` は `kani verify-std -Z unstable-options ./library` に `-Z function-contracts -Z mem-predicates -Z float-lib -Z c-ffi -Z loop-contracts -Z quantifiers -Z stubbing` と `--no-assert-contracts` を付け、`--cbmc-args --object-bits 12` を指定する（基準スクリプト blob SHA `b996564989b1d15d3ceb1ec8a17e4120e8e2ebf4` を確認済み）。実際の Kani commit で `--help` を確認し、スクリプトが suppression を暗黙に付与することを避けるため、ビルド済みの Kani wrapper を直接呼ぶか、実験用に明示的なフラグを受け取るスクリプトを作る。全コマンドを保存。単に既存 wrapper を呼んだ結果を assertions-on と誤記しない。
- `tool_config/kani-version.toml` および CI の設定を読み、実行に必要な features, harness names, bounds, timeouts を確定。`kani list` で完全な harness 名と存在を検証する。元PR報告の harness:
  - `slice::verify::align_to_from_u16::align_to_u8`
  - `slice::verify::align_to_mut_from_char::align_to_mut_u8`
  - `slice::verify::align_to_mut_from_u32::align_to_mut_u8`
  - `ptr::verify::check_align_offset_u16`
  - 関連する8つの `ptr::verify::check_align_offset*`（実際に列挙・重複除去する）。
- 最初に基準コミットと PR patch について assertions-on/off の2設定、最小1 harness を実行。成功すれば4件へ拡大し、関連 harness を回帰確認。assertions-on で失敗するのは当該 precondition なのか確認。別障害で失敗する場合は区別し、依存する他PRを勝手に混入しない。必要なら別ベースラインの感度分析を行い、差分を明示する。
- 実行コマンドの参考（構文は pin の help で確認、仮定で実行成功としない）:
```
/path/to/kani/scripts/kani verify-std -Z unstable-options ./library \
 -Z function-contracts -Z mem-predicates -Z float-lib -Z c-ffi \
 -Z loop-contracts -Z quantifiers -Z stubbing \
 --harness <confirmed-exact-name> --exact -p core --features core/kani \
 --cbmc-args --object-bits 12
```
  suppression モードのみ、`--cbmc-args` より前に `--no-assert-contracts` を挿入。パラメータが pin で非対応なら確認した方法に変更する。timeout は事前固定（例: harness ごとに 600 秒、延長は別記録）。

## 2. P1: 事前登録・凍結された #622 実験（最優先）
`protocol/pr622.md` を書いてハッシュ固定してから比較 run に進む。公開PRを既に読んだ retrospective ケースであるため blinded validation とは主張しない。参照仕様は旧契約や新契約そのものではなく、モジュラ逆元の数学的定義、対象 API の documentation と unchanged constraints に基づく。参照仕様の妥当性に疑義があれば記録し、結果に合わせて書き換えない。事後の修正は別 version で感度分析する。

### 2.1 介入（実装と検証設定を分離）
ソース上の original attributes: `m.is_power_of_two()`, `x < m`, `x % 2 != 0` と、`#[cfg_attr(not(kani), safety::ensures(... % m == 1))]`。PR は oddness を `m == 1 || x % 2 != 0` にし、右辺を `1 % m` に変更。実ファイル/差分を読んで確認する。以下は候補IDの要件であり、未確認の Rust 構文を強制するものではない。

| ID | ソース変更 | 設定 / 目的 |
|---|---|---|
| O | none | 元の失敗および suppression による見え方 |
| G | guard only | `m == 1 || x % 2 != 0`、元の post は保存 |
| P | post only | rhs `1 % m`、元の pre は保存 |
| GP | actual PR patch | guard + post、元の `cfg_attr(not(kani),...)` は保存 |
| D | oddness pre のみ削除 | blanket relaxation、他 pre は残す |
| S | 当該 pre check のみを scoped に無効化（可能なら） | semantics と証拠を分離した genuine suppression。単に pre を true にするのは D であって S ではない。機構が存在しなければ NOT_APPLICABLE |
| GPE | GP + post を Kani で有効化 | 本体検証では未実測だった保証 |
| GE | G + post を Kani で有効化 | 旧 post の不整合を実際に検査する対照 |
| DE | D + corrected post を Kani で有効化 | overadmission の対照 |
| I | 旧契約を変えない実装修復（可能なら） | `m == 1` の caller 経路を早期 return で回避する等、旧内部 API 契約を維持して公開 API 要求を満たす設計。既存契約と実際の要求を保てるか独立に確認。mod_inv 自身に `(0,1)` を受け入れさせるなら旧 pre と矛盾するので、無理に同等候補としない。 |

O,G,P,GP は2×2全因子を必ず同一 harness と同一 assertions-on 設定で測定し、できれば off 設定でも測定する。GPE の全 proper subset のうち実現可能な構成を追加（例: E 単独、P+E、G+E、GP 等）。DE も構成の差分を明示する。比較母集団・排他的代替・inapplicable な edit の組合せを事前に定義する。**非単調な述語では直下の部分集合だけの失敗から包含極小性を主張してはならない。** 全 proper subset の実測または明示的な正当化が必要。局所回復プール内の極小性と、全探索空間での極小性を分離。

### 2.2 検証モードと参照評価
各候補について同じ harness / bounds / solver / compiler で A=dependency assertions enabled（主実験）, B=`--no-assert-contracts`（upstream CI 設定の対照）を実施。元の post がコンパイルから除外される事実は、dependency assertions の無効化とは異なる。E の有効化が当該版で不可能/高コストなら UNKNOWN/TIMEOUT を保存し、enabled だが通過したとはしない。局所 PASS は全指定 harness が成功し、unwinding checks、relevant assertions が確認できた場合のみ。harness なしの vacuous success、unsupported、unwind bound failure、compiler/build error を PASS/FAIL に混ぜない。

参照仕様の検査は局所 harness と独立に実行・証拠を保存する。次の義務を別々に扱う:
1. REQUIRED_DOMAIN：必要な有効入力（特に x=0,m=1）が候補契約で許容されるか。
2. ADMISSIBLE_DOMAIN：`m>1` の偶数 x を誤って許容しないか。`m` power of two と `0<=x<m` を保存して評価。
3. POST_DEFINED / POST_NONEMPTY：要求領域で post が定義され、少なくとも許容結果を持つか。旧 rhs 1 は m=1 で不可能。refutation は SMT/model witness として保存。
4. POST_IMPLIES_REFERENCE：許容出力が参照逆元関係 `(x*y) mod m = 1 mod m` を含意するか。実際の Rust `wrapping_mul` と理想整数の違いを検証/明示し、power-of-two modulus での合同性、型幅、その他前提を扱う。contract entailment counterexample は実装バグの証明ではない。
5. IMPLEMENTATION_REFERENCE：実際の `mod_inv` または該当する公開 API の参照義務を独立の Kani harness で確認する。参照入力を旧 precondition で狭めない。新規 harness は既存 harness と区別して保存し、入力 reachability / nonvacuity を確認。`proof_for_contract` の仮定が参照義務を暗黙に仮定しないことを確認する。ref harness が書けない/実行不能なら UNKNOWN、数学的証明や縮約 Z3 の結果とは別欄。
6. EVIDENCE_COVERAGE：どの obligations が実際に検査され、suppressed/compiled-out/assumed/unknown だったか。仕様適合と証拠の有無を別々に扱い、未確認を失敗にしない。別途証明した保証は scope と証明根拠を記録したうえで利用可能。

各義務は `PROVED`, `REFUTED`, `UNKNOWN`, `NOT_APPLICABLE` を区別し、根拠、scope、反例/証明ログをリンクする。参照契約を同じ実装結果から逆算して正解とする循環を避ける。人間の独立レビューが無ければその旨明記。

### 2.3 出力と事前判定規則
`actual_replay.csv` の最低列: case_id,variant_id,edit_ids,base_sha,patch_sha256,kani_sha,cbmc_version,mode,harness_id,harness_scope,command_id,elapsed_s,exit_code,verdict,failed_property_ids,unwind_status,pre_checked,post_checked,ref_domain,ref_no_overadmit,ref_post_defined,ref_post_nonempty,ref_post_entailment,ref_implementation,ref_evidence_status,log_sha256。ハーネスごとの row と variant ごとの集約を別ファイルにする。verdict enum: PASS/FAIL/TIMEOUT/UNKNOWN/BUILD_ERROR/UNSUPPORTED/NOT_RUN/NOT_APPLICABLE。exit code だけで判定せず実際の property と summary を解析、raw logs 保存。

`frontier_actual.json` に実測 PASS 候補の raw-minimal family と、footprint + reference semantic loss の Pareto frontier を記録。証拠ギャップを意味損失に混ぜず、別 policy/別 frontier を作る。未知義務は区間または loss family で扱い、Theorem 4.3/4.4 の独立性を満たさない場合は保守的 bounds と表示。`q` の粒度と optional/hard obligations を先に固定し、raw edit set を厳密に記録。同一 label は tie とし candidate identities と label frontier を区別。未知の局所 verdict は frontier の完全性を保証しない。

- **SUPPORTED (局所・case-specific):** O fails on target check with assertions on; G passes; GP passes; G is strict edit subset of GP; G has a demonstrable reference gap; GP resolves that gap at the specification level. Zero-loss evidence for implementation additionally requires independent reference proof. Then a raw-minimal-only search cannot retain GP, and the zero-loss frontier may be missed if no alternative raw-minimal zero-loss label exists in the declared pool. Verify the latter explicitly; G and GP alone do not prove all raw minima fail.
- **REFUTED / LIMITED:** G fails; GP fails; G and GP both meet the reference; or an implementation-only/other raw-minimal candidate achieves the same zero-loss frontier label. Report the exact distinction, not a forced success. If unrelated failures or incomplete coverage, INCONCLUSIVE. Do not infer practical frequency or speed-up.
- Important: corrected post in GP is still Kani-disabled. Do not call GP a zero-loss *evidence* repair unless an independent adequate proof is obtained. GP may be zero-loss only under specification policy.

## 3. P2: #625 / #627 replication (only after #622 baseline, but execute within the same task if feasible)
Both base `6503980d324f6b44bf372da0d1204920bfbf6f97`.
- #625 head `b739b186aaf736c7857b5e96351791972149aba8`. Start with `slice::iter::verify::verify_tup::{check_next_back_unchecked,check_advance_back_by}` after confirming exact harness names. Original, guarded pre only, guarded post only, actual paired change, deletion of targeted clauses, suppression modes. The actual PR changes many APIs, including equal-address case; distinguish full PR and scoped modeled edit. Test that nonzero offsets still require valid allocation, zero offset on dangling pointers is allowed under other required constraints, and no UB/invalid reference evaluation is introduced. Do not infer Rust provenance semantics from Boolean proxy.
- #627 head `f4c677ce3794f4d8c7fa63f7c73a9236eeb8d6a5`. Start `ptr::non_null::verify::non_null_check_as_uninit_slice_mut`, then `non_null_check_slice_from_raw_parts`, `non_null_check_as_uninit_slice`, `non_null_check_len` after confirming paths. Original, metadata-based replacement, deletion of only offending conjunct, suppression, input restriction (only if syntactically/semantically implementable; narrowing public safe constructor input has an independent domain cost). Distinguish a model's permissive output relation from actual implementation counterexample. Preserve pointer-address/nonnull clauses. Use independent metadata length and safe-construction scope checks.
- Use `variants.csv` as mapping of 18 existing model variants, not as ground-truth labels for real Kani. A real variant that has no exact analogue is NOT_APPLICABLE with explanation. Expand to actual 18 analogues where possible and publish denominator of attempted/completed. Do not cherry-pick successful cases. Additional #623/624/626 remain qualitative unless separately replicated.

## 4. P3: results, reproducibility, manuscript update
- Preserve actual, historical author-reported, reduced, mathematical, and SMT evidence as separate categories. Add an actual-results section with per-variant and per-harness table, discrepancy matrix against proxy where semantics match, reference assessment, and measured raw/full frontier. Show adverse results and timeout/unavailable separately. No population estimates from a purposive episode. If upstream replay fails entirely, retain revised paper as reduced-model study; record failure and do not fabricate actual rows. Do not replace existing 18-model Table 3 numbers with actual results unless the new denominator and scope are identical; otherwise create an additional table.
- Review-ready `paper.tex` already removes legacy appendix/citation, adds 2 listings, adjusts notation and bibliographic records. Preserve these changes; update abstract/claims/evaluation/threats/conclusion ONLY based on actual results. Keep method limitations. Existing `Anonymous author` is review mode; do not assume venue-specific double-blind compliance. Verify all bibliography metadata (not only refs 7–9) with primary bibliographic records, remove unverifiable refs or mark them appropriately, and check claim alignment. Do not introduce new theorem merely to rescue hypothesis. Lean mechanization and second independent project are optional separate tracks, not substitutes for replay.
- Run all 5 existing scripts plus new checker tests (including zero harness, timeout, failed check, ties, nonmonotone minimality, exact GP subset test). Compile LaTeX twice, resolve undefined references and inspect rendered pages. Provide reproducible command `reproduce.sh` or equivalent; include resource/time budget and dependency installation instructions; avoid hidden environment changes.
- Deliver `REPLAY_REPORT.md` (Japanese summary with evidence locations, completed/blocked per phase, GO/HOLD/REDESIGN judgment, unexpected results), `protocol/`, `patches/`, `logs/`, `reference/`, `results/`, `tests/`, manuscript PDF/TeX and SHA256 manifest. The GO criterion here is a defensible case-specific result, not peer-review acceptance. If base toolchain unavailable, record exact blocker, full attempted commands and version outputs; if possible execute a separately labeled standalone Rust/Kani reproduction, not upstream replay. Never mark unexecuted work as complete.

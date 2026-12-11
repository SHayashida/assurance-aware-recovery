# 実験報告

## 判定

**基盤整備は完了。上流PR #622での仮説検証は HOLD（判定保留）。**
環境確認、Kaniビルド、上流実験、結果集計を独立して起動できる。
検証コマンド6件の完了記録と生ログを使って再開し、コンパイラとソルバーを
再起動せずに記録と集計を復元した。環境・ビルド・集計についても再利用を確認した。
手順は [README.md](README.md)、確認結果は
[再開ログ](logs/pipeline-resume-check.log) と
[集計の再利用ログ](logs/pipeline-aggregate-check.log) にある。

## 工程別結果

| 工程 | 結果 | 根拠 |
| --- | --- | --- |
| P0 固定ソース・ツール | 上流の指定baseとPR差分を照合。著者報告版Kaniをビルドし、固定RustとCBMC 6.10.0を確認 | [ソース記録](protocol/source.json)、[環境記録](state/pr622-pinned/environment/000002/record.json)、[Kaniビルド記録](state/pr622-pinned/build/000002/record.json) |
| P0/P1 著者報告版の上流検証 | OとGP、アサーション有効・抑制の4実行がすべて `BUILD_ERROR`。両候補の `kani list` もコンパイル段階で停止 | [実行CSV](results/pr622-pinned/actual_replay.csv)、[工程記録](state/pr622-pinned/verify/000002/record.json) |
| P1 上流比較・参照仕様 | 136枠のうち132枠が未実行。上流の独立参照ハーネスは未実行。測定で確定した局所PASS候補がなく、包含極小修復族とPareto frontierは未確定 | [実行内訳](results/pr622-pinned/measurement_summary.json)、[frontierの集計](results/pr622-pinned/frontier_actual.json)、[数学的参照仕様](reference/PR622.md) |
| P2 #625/#627 | 著者報告版での上流ハーネスは未実行。パッチと独立参照用のコードを保存 | [拡張プロトコル](protocol/pr625-627.md) |
| P3 回帰・論文 | 縮約モデルの5スクリプトを再実行し、保存済み結果と一致。SMTはZ3 4.16.0.0でクエリ・期待値・判定が一致。チェッカー12テストを実行。改訂稿に上流ビルド失敗と別スコープの実行結果を追記 | [縮約モデルログ](logs/reduced-models.log)、[テストログ](logs/checker-tests.log)、[論文TeX](manuscript/paper.tex) |

## 上流実験を止めた条件

著者報告版のKani `152c6a8c875d9886a67e229247b4826d6105ccfd` が使う
Rust `nightly-2026-02-05` は、固定baseの `core` をコンパイルする段階で
`rustc_do_not_implement_via_object` などの内部属性を受理しなかった。
4件とも検証のプロパティに到達していない。したがって元の事前条件違反も、
G/P/GPの効果も上流では未確認である。プロトコルの先行ハーネス判定に従い、
比較行列の残りを開始しなかった。著者報告版とbaseの設定が指定する
Kani `d4df833c8f8f18e632e7b0a7945bb2161f708990` は、
RustとCBMCも異なる。両者の測定は独立した実験として扱う。
[最初のコンパイルログ](logs/pr622-pinned/622-O-list.000001.log)、
[base側のピン確認](logs/upstream-pin-inspection.log)。

base側のピンによる感度分析は別プロセスで開始した。Kani
`d4df833c8f8f`、Rust `nightly-2025-11-25`、CBMC 6.8.0の準備は完了し、
最初のハーネス列挙は600秒でタイムアウトした。報告時点で
先行ハーネスの直接検証を実行中であり、感度分析の検証判定は未確定。
この実行の途中ファイルは配布用チェックサムのスナップショットから除いた。
個々の完了コマンドのハッシュは実行台帳に記録される。
[感度分析プロトコル](protocol/pr622-sensitivity.md)、
[ツールチェーン記録](logs/sensitivity-toolchain.log)、
[列挙ログ](logs/pr622-upstream-pin/622-O-list.000001.log)。

## 独立した補足実行

- 分離Kaniの最初の起動試行ではCLIフラグが不足し、次の試行では
  抽出ソースのコンパイルで停止した。修正後の27件と併記できるよう、
  診断を [初回ログ](logs/standalone-kani-launch.log) と
  [再試行ログ](logs/standalone-kani-retry-launch.log) に保存した。
- 抽出した逆元関数のRust実行は、法65,536以下の全65,536ケースと、
  それより大きい法の282境界ケースで整数の参照関係を満たした。
  [Rust実行ログ](logs/standalone-rust/native-exec.log)
- 著者報告版を使った独立Kaniハーネスでは、法1と法256以下の非単位法で、
  返り値の整数合同式と指定した到達性を確認した。比較対象は抽出した
  算術本体であり、上流の公開APIや実際の呼び出し側の検証範囲を含まない。
  [分離Kani結果](results/standalone-kani-checked/standalone_replay.csv)
- 全幅の非単位法の独立ハーネスは600秒でタイムアウトし、実装保証はその範囲で
  未確認。2入力の分離比較では、アサーション有効時にOとPは奇数性の事前条件で
  失敗し、GとGPは成功した。GEは有効化した旧事後条件で失敗し、GPEは成功した。
  有効時は6成功・6失敗、抑制時は12成功だった。
  [分離Kani結果](results/standalone-kani-checked/standalone_replay.csv)
- 分離比較の有効時の包含極小候補はGとD。仕様上のPareto frontierはGと、
  同じ損失ゼロのラベルを持つGP・GPEで構成される。極小候補に限定すると
  この損失ゼロのラベルが落ちる。証拠を加えた計算では、GPEの事後条件チェックを
  2入力に限って評価し、全幅の独立実装保証は不明として扱った。
  [分離比較のfrontier](results/standalone-kani-checked/frontier_standalone.json)
- 独立参照は数学上の逆元関係と関連APIの制約を根拠にした。
  独立した人間による要件レビューは未実施。
  [参照仕様](reference/PR622.md)

## 再現性の確認範囲

現在の隔離コンテナで停止・再開に使う永続記録、ビルド成果物のハッシュ照合、
集計再利用を確認した。第三者向けの新規コンテナ手順を記録したが、
同じ依存物を取得し直すクリーン環境での通し実行は行っていない。
`baseline/SHA256SUMS` で添付資料を照合済み。既存のSen24の作業と証明書は
この実験の作業領域から分離し、上流への変更は送信していない。

## 追補01 — 契約の活性化、部分証拠、ツールチェーン

追補の起点は **2026年12月10日 00:20:43 JST**。その時点で著者版の上流試行
4件、リポジトリ指定版の先行ハーネス3件、抽出Kani実験27件が記録されていた。
取得済みCSVのハッシュと判定は
[起点スナップショット](results/addendum-01/draft_cutoff.json) に保存した。
追補後に到着した行は別フラグで識別できる。
[凍結した追補](protocol/addendum_01.md) · [追補SHA-256](protocol/addendum_01.sha256)

### 上流の再現性とスコープ

著者報告版は以前の4件すべてが `BUILD_ERROR` のまま。リポジトリ指定版では
`core` のコンパイルに成功し、元のO・モードAが先行ハーネスの奇数性契約で
反例を報告した。O/GP/Gの列挙は600秒でタイムアウトした。O・モードB、
GP・モードA/B、G・モードA/Bの直接検証は成功したが、凍結済みの列挙条件により局所判定は
`UNKNOWN` とした。更新CSVにはツール出力とプロトコル判定を両方残した。
感度分析の8枠のうち6件をこの版に保存した。Pの列挙は別プロセスで継続中で、
そのA/B検証結果はこの版には含めていない。
[更新CSV](results/addendum-01/actual_replay.csv) · [ツールチェーン整合性](results/addendum-01/toolchain_compatibility.json)

履歴から著者報告版と同じピンを指定する `d106d2f1dce5` を特定した。
対象の関数本体とハーネス群のソースは一致したが、この版には既にGPが入り、
検証スクリプト、CI設定、周辺の契約にも差分がある。代替コミットの
調査はソース監査までで、ビルドや検証は未実施。
[版の比較とマクロ監査](reference/source_compatibility_audit.md)

### 各保証義務とfrontier

分離GEは旧事後条件の `mod_inv::{closure#3}.assertion.5` 自体で失敗した。
法1の入口coverは到達、復帰coverは非充足だった。GPEおよびDEは
修正後の事後条件が実際に検査され、法1の入口と復帰を確認した。
非単位法の独立した全幅検査は600秒でタイムアウトしたため、
実装全域の保証は `UNKNOWN`。旧事後条件の法1での含意は空虚で、
非空性とは別に記録した。

内部スコープでIは旧契約を維持し、`(0,1)` を許容しない。クライアント
スコープではアラインメント1の公開APIでIの分岐がゼロを返すことをソースから確認した。
独立上流ハーネスと局所修復の実測はまだなく、Iの極小性を含めて判定は未確定。
両スコープで候補を保持し、確認済みPASS、確定損失、未知義務、証拠範囲、
条件付きCertain/Possible境界を分けた。候補間の独立性と正確な損失族を
確認できないため、定理4.3/4.4に対する実測上の出力は保守的近似である。
分離モードAの保証考慮型frontierの確実側の下界にはG・GPEが入り、
可能側の上界にはD・DE・DP・G・GP・GPEが入る。
[更新frontier](results/addendum-01/frontier_actual.json)

同梱のZIP 1件と保存済み手渡し資料の16ファイルをSHA-256で照合した。
旧版・新版ZIP間の一致は提供された監査情報として区別した。
完了済みの測定とビルドは実行し直していない。
[手渡し資料照合](results/addendum-01/handoff_integrity.json) · [追加チェッカーを含むテスト](results/addendum-01/checker-tests.log)

## 追補02 — 上流ハーネスによる個別検証

**最終判定は SUPPORTED。** 対象は固定base、リポジトリ指定ツールチェーン、
上流ハーネス `slice::verify::align_to_from_u16::align_to_u8`、
モードA、逆元の内部契約を評価する仕様損失ポリシーに限る。
[追補](protocol/addendum_02.md) · [凍結時点](results/addendum-02/freeze_cutoff.json)

Pの両モードが、既に起動していた直列ジョブで追補の凍結後に完了した。
O・G・GPの6件は凍結時点で取得済みだった。8件の生ログと台帳を再利用し、
ビルド、検証、ハーネス列挙は再実行していない。

| 候補 | Aの個別判定 | Bの個別判定 | 旧プロトコル A / B | 列挙 |
| --- | --- | --- | --- | --- |
| O | FAIL | PASS | FAIL / UNKNOWN | TIMEOUT |
| P | FAIL | PASS | FAIL / UNKNOWN | TIMEOUT |
| G | PASS | PASS | UNKNOWN / UNKNOWN | TIMEOUT |
| GP | PASS | PASS | UNKNOWN / UNKNOWN | TIMEOUT |

AではO・Pの奇数性の事前条件が反例を報告し、G・GPの対応する到達可能な
事前条件が成功した。同じ式を持つ到達不能な別プロパティは区別した。
BのPASSは依存先チェックを抑制した条件でのスライス契約の結果である。
両モードで逆元の事後条件はコンパイル対象外。したがって独立した全幅の
逆元実装保証や、リポジトリ全体のカバレッジは未確定である。
列挙の600秒はエミュレーション環境での実行予算として記録した。
[判定CSV](results/addendum-02/targeted_replay.csv) · [プロパティ監査](results/addendum-02/target_property_audit.json)

### Theorem 4.1 の直接判定

GはPASSし、唯一の真部分集合OがFAILのため包含極小である。GPはPASSするが
Gを真部分集合に持つ。GPの内部仕様ラベルは、事前・事後条件の両方の
フットプリントと空の損失集合を持つ。Gの旧事後条件には非空性の損失がある。
未計測候補も含めた13候補のうち、D系は過剰許容、E・PEは必要入力の欠落、
GEは非空性、Iは実装フットプリント、GPEはGとGPを含むことで、GPを弱支配する
包含極小候補から外れる。このため、未知の局所適格性が残っていても、
GPラベルに対する一致条件の反例は確定した。D・I・GE・GPEの追加実行は
この判定に必要なかった。
[全13候補の判定証明](results/addendum-02/theorem_4_1_witness.json)

公開APIの**仕様のみのポリシー**ではGがGPの公開ラベルを弱支配するので、
同じGPラベルに対する反例は **REFUTED**。独立した実装保証を含めた
公開APIポリシーでは **INCONCLUSIVE**。公開APIにおけるIの実装保証と局所適格性は
未計測のまま保持した。内部仕様・保証ポリシーの条件付きCertain/Possible境界では
ともにG・GPが残る。これは確認済み局所PASS集合に対する結果であり、
共通のコードと検査設定による証拠の相関や未計測候補があるため、
全frontierの完全性は主張しない。
[条件付きfrontier](results/addendum-02/frontier_actual.json)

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

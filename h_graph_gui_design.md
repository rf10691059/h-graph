# 階層型グラフ編集エンジン (H-Graph GUI) 基本設計書

**Version:** Rev.2  
**Status:** Draft  
**Focus:** Configuration Management & Mathematical Traceability

## 1. 目的と位置づけ

本システムは、階層構造を持つグラフを厳密に編集・検証・再利用可能にする汎用エンジンである。単なる描画ツールではなく、構成管理（Configuration Management）機能を持つ数理モデルエディタとして定義する。

**主な用途:** 論理回路、量子回路、計算機アーキテクチャ、数理図式（ZX計算等）

**コアバリュー:** 直感的なGUI操作と、厳密な**数学的追跡可能性（Traceability）**の両立

## 2. 基本思想（Design Principles）

### 2.1 階層的カプセル化 (Strict Encapsulation)

- ノードは内部にグラフを保持可能な「固定枠コンポーネント」とする
- 親ノードは子ノードの内部構造を直接参照しない
- 外部との接続は、必ず境界に定義された「ポート」を通じて行う

### 2.2 ポート駆動トポロジー (Port-Based Topology)

- 接続は Port → Port の一貫した規則のみで行う
- 階層を跨ぐ直接エッジ（Jump Edge）は禁止する
- 境界ではポート合成（Port Export/Binding）を行う

### 2.3 構造的同一性 (Structural Identity)

- コンポーネントの同一性は、視覚的配置ではなく「内部構造（トポロジー）」によって定義する
- 見た目が同一でも、構造ハッシュが異なるインスタンスは別物として扱う

## 3. グラフデータモデル

本システムの核となる、識別子と構成要素の定義。

### 3.1 識別子体系 (Identity System)

全てのグラフ要素（Node, Edge, Graph）は、以下の3層のIDにより管理される。

| ID種別 | 名称 | 定義・役割 |
|--------|------|---------|
| Instance ID | UUID | ランタイム上でユニークな個体識別子。オブジェクトの生成ごとに新規発行される。 |
| Source ID | Provenance | 「どこから来たか」を示す系譜情報。複製元やテンプレート（雛形）への参照ID。 |
| Semantic Hash | Structure | 内部構造（トポロジー＋属性）から決定論的に生成されるハッシュ値（Merkle Hash相当）。 |

#### IDのライフサイクルと振る舞い

- **テンプレート実体化時 (Instantiation):**
  - Source ID ← Template ID

- **コピー＆ペースト時 (Copy & Paste):**
  - Instance ID ← 新規発行
  - Source ID ← 元の Source ID を継承（兄弟関係を維持）

- **変更検知 (Change Detection):**
  - Semantic Hash により、グラフ同型性（Graph Isomorphism）の $O(1)$ 判定を実現

### 3.2 構成要素定義

- **Node:** ポート集合、内部グラフ、および上記3種のIDを持つコンテナ
- **Port:** 型（Type）、方向（Direction）、役割（Role）を持つ接続インターフェース
- **Edge:** 同一階層内でポート同士を接続する有向リンク
- **Hierarchy:** ノード包含による木構造（DAG）。自己包含（循環参照）は禁止

## 4. 意味論レイヤ (Semantics)

### 4.1 ポート意味論

- **属性:** 型（Qubit, Classical, Bus等）、方向（Input/Output/Duplex）、多重度

### 4.2 エッジ意味論

- **メタデータ:** 遅延（Delay）、重み（Weight）、位相（Phase）、クロック領域（Clock Domain）

## 5. 階層操作仕様

### 5.1 統合 (Grouping)

- 選択されたノード群を新たな親ノードへ内包する
- 外部接続は親ノードのポートとして再定義される

### 5.2 分解 (Ungrouping)

- 親ノードを削除し、内部グラフを展開する
- 外部接続の再配線処理を伴う

## 6. 編集・操作モデル（Traceability Focus）

操作種別ごとのIDおよびハッシュの遷移ルールを定義する。

### 配置 (Instantiation)

- **Action:** Templateからインスタンスを生成
- **Instance ID:** 新規生成
- **Source ID:** Template ID
- **Semantic Hash:** TemplateのHashを初期値として継承

### コピー (Deep Copy)

- **Action:** 既存インスタンスの複製
- **Instance ID:** 新規生成
- **Source ID:** オリジナルのSource IDを保持（オリジナルとクローンは同一系譜）
- **Semantic Hash:** オリジナルと同一

### 変更 (Mutation)

- **Action:** ノード属性変更、配線変更、内部構造変更
- **Effect:** 編集が発生した瞬間、当該ノードからルートノードまでのパス上の全 Semantic Hash を再計算・更新する（ダーティフラグの伝播）

## 7. 制約と検証 (Validation)

システムは常時監視デーモン（またはフック）として以下を検証する。

### 構造的整合性 (Structural Integrity)

- **同型性チェック:** Semantic Hash を比較し、テンプレートとインスタンス間の意図しない乖離（Unlinked changes）を検知
- **更新追従:** Source ID をキーとして、テンプレート定義が更新された際の影響範囲（Impact Analysis）を特定する

### その他制約

- 階層循環の禁止
- 型不整合の禁止
- 幾何学的制約の準守

## 8. アーキテクチャ構成

### 分離原則

- **Model:** グラフ構造（ID, Hash, Topology）は純粋なデータモデルとして保持
- **View/State:** UI状態（選択範囲、ズーム率、スクロール位置）はモデルから分離して管理

### レイヤ構成

- **Core Graph Model:** ID管理、ハッシュ計算、トポロジー保持
- **Validator / Rewriter:** 制約チェック、同型性判定、最適化エンジン
- **Renderer / GUI:** 可視化、ユーザー操作

## 9. 履歴と系譜 (History & Lineage)

### Command Pattern

Undo/Redoは不可分なコマンド単位で管理し、状態のスナップショットまたは差分を保持する。

### Lineage Tracking

Source ID の連鎖（Chain）を辿ることで、「この回路部品はどのライブラリバージョンの、どのコンポーネントから派生したか」を追跡可能にする。

### Diffing strategy

変更前後の Semantic Hash 比較により変更有無を即座に判定し、構造差分比較により論理的な変更箇所（視覚的移動ではない本質的な変更）のみを抽出・可視化する。

## 10. 拡張・応用 (Future Work)

- **Export:** Qiskit / Verilog / ZX-calculus へのトランスパイル
- **Optimization:** Rewriteエンジンによるグラフ書き換えと、その前後での Semantic Hash 検証（等価性保存の確認）
- **Regression Test:** 最適化前後での変換不変量（Invariant）の自動検証

## 11. 開発優先順位 (Roadmap)

- **P0:** Core Data Model - ID体系（Instance/Source/Hash）とMerkle Hash計算ロジックの実装
- **P1:** Constraints - 階層構造制約と固定枠ノードの挙動実装
- **P2:** History - Undo/Redo機構とLineage管理の実装
- **P3:** Semantics - 詳細な配線ルールと意味論バリデーターの実装

## 本設計のメリット（For Quantum Full-Stack Architect）

量子フルスタック・アーキテクトとしての視点における、本設計の具体的利点。

### 再現性の保証 (Reproducibility)

「以前動作した回路」と「現在の回路」が数理的に（Hashレベルで）同一かを即座に判定可能。物理実験時のパラメータドリフト（環境要因）と、論理設計の変更（設計要因）を明確に切り分け、デバッグ効率を最大化する。

### 最適化の正当性検証 (Verification)

コンパイラやトランスパイラによる回路最適化の前後で、論理的等価性が保たれているかを構造ハッシュや部分グラフ同型判定を用いて数学的に検証する基盤となる。

### 堅牢なライブラリ管理 (Library Management)

基本量子ゲートや算術回路ユニット（Adder, Multiplier等）をテンプレート化。これを利用する全インスタンスを追跡し、バグ修正や仕様変更を一括適用（あるいは意図しない変更の検知）が可能となる。

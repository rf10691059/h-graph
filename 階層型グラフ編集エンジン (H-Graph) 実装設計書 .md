# 階層型グラフ編集エンジン (H-Graph) 実装設計書 

**Version:** 1.1
**Language:** Python 3.10+
**Framework:** PySide6 (Qt for Python)
**Target:** QSVT Visual Editor for Quantum Computing

---

## 1. 概要

### 1.1 プロジェクトの目的

このH-Graphは、量子アルゴリズムをはじめとする数理構造の設計・変形・検証を視覚的に行うための階層型グラフエディタの雛形である。

**最終目標**: ある数理的構造を表すグラフから、それが最適化された状態までがこのグラフエディタ上で自然に導かれること。具体的には、QSVTを提案初期の実装から、現在提案されている改良型までの変形がグラフエディタ上で自然に再現できることを目標にする。

### 1.2 設計方針

- **計算科学重視**: Pythonの強みを活かした数値計算ライブラリとの親和性
- **GUI/Core分離**: ドメインロジックとUIの疎結合設計
- **型安全性**: 厳密な型ヒントによる堅牢な設計

---

## 2. モジュール構成

```
h_graph/
├── core/                        # [Domain Layer] 純粋な数理モデル
│   ├── domain/
│   │   ├── ids.py               # 3層ID体系の定義
│   │   ├── models/              # Entity定義（Node, Edge, Port, Graph）
│   │   └── values/              # Value Objects（Point, Size, Enums）
│   ├── services/                # Domain Services
│   │   ├── merkle.py            # ハッシュ計算ロジック
│   │   ├── validation.py        # 構造整合性チェック
│   │   └── isomorphism.py       # 同型性判定
│   └── events/                  # Observer Pattern
├── application/                 # [Application Layer] ユースケース制御
│   ├── commands/                # Command Pattern (Undo/Redo)
│   ├── history.py               # UndoStack管理
│   └── registry.py              # テンプレート管理
├── infrastructure/              # [Infrastructure Layer] 入出力・変換
│   ├── persistence/             # JSON永続化
│   ├── adapters/                # 外部連携（NetworkX, Qiskit）
│   └── diffing/                 # 構造差分検出
└── gui/                         # [Presentation Layer] PySide6
    ├── canvas/                  # グラフキャンバス
    ├── items/                   # 描画アイテム
    └── main_window/             # メインウィンドウ
```

---

## 3. 計算モデル

### 3.1 ノードの役割

| ノード種別           | 計算的意味 | 量子計算での例       |
| -------------------- | ---------- | -------------------- |
| **入力ノード** | 初期状態   |                      |
| **処理ノード** | 関数適用   | ゲート操作、QSVT回路 |
| **出力ノード** | 計算結果   | 測定、期待値         |

### 3.2 階層構造

処理ノードは内部グラフを持つことができ、数理構造の各要素を階層的に表現できる。

---

## 4. 3層ID体系

### 4.1 ID定義

```python
from dataclasses import dataclass
from typing import NewType

InstanceID = NewType('InstanceID', str)  # UUID
SourceID = NewType('SourceID', str)      # テンプレートID
SemanticHash = NewType('SemanticHash', str)  # Merkle Hash

@dataclass(frozen=True)
class Identity:
    instance_id: InstanceID
    source_id: SourceID
    semantic_hash: SemanticHash
```

### 4.2 IDのライフサイクル

| 操作               | Instance ID | Source ID     | Semantic Hash |
| ------------------ | ----------- | ------------- | ------------- |
| テンプレート実体化 | 新規生成    | Template ID   | 継承          |
| コピー＆ペースト   | 新規生成    | 元のSource ID | 同一          |
| 編集               | 不変        | 不変          | 再計算        |

---

## 5. 将来の拡張

### 5.1 ユーザー定義ノード

```python
# 将来のAPI設計案
hadamard_def = NodeDefinition(
    name="Hadamard",
    ports=[
        PortSpec("qubit_in", direction="input", type="qubit"),
        PortSpec("qubit_out", direction="output", type="qubit"),
    ],
    implementation="qiskit:HGate"
)
```

### 5.2 グラフ変換ルール

ユーザーがノードの結合・分割法則を定義し、システムが自動でパターンを検出・適用。

### 5.3 量子コンピュータ連携

```python
# 将来のAPI設計案
circuit = graph.compile_to_qiskit()
backend = QuantumBackend.connect("ibm_quantum")
result = backend.run(circuit, shots=1000).result()
```

---

## 6. 外部ライブラリ連携

### 6.1 NetworkX

グラフ解析アルゴリズムの適用（最短経路、中心性解析等）

### 6.2 Qiskit

量子回路へのコンパイル・エクスポート、将来的には実機接続

---

## 7. 参考文献

- A Grand Unification of Quantum Algorithms (Martyn et al., 2021)
- Quantum singular value transformation without block encodings:
  Near-optimal complexity with minimal ancilla (Chakraborty et al., 2025)
- ZX-calculus for the working quantum computer scientist (Wetering, 2020)
- Picturing Quantum Processes: A First Course in Quantum Theory and Diagrammatic Reasoning (邦訳 : 圏論的量子力学入門) (Bob Coecke, Aleks Kissinger, Cambridge University Press, 2017)

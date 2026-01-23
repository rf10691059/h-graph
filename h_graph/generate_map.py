import os
import ast

# 探索対象の設定
TARGET_EXTENSIONS = {'.py'}
# 除外するディレクトリ
IGNORE_DIRS = {
    '__pycache__', '.git', '.idea', '.vscode', 'venv', 'env', '.venv',
    'dist', 'build', '.pytest_cache', 'h_graph.egg-info', 'node_modules'
}
OUTPUT_FILE = 'project_map.txt'

def get_definitions(file_path):
    """Pythonファイルからクラスと関数の定義（シグネチャ）だけを抽出する"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            # 空ファイルの場合はスキップ
            if not content.strip():
                return []
            tree = ast.parse(content)
    except Exception as e:
        return [f"    (Error parsing file: {e})"]

    definitions = []
    
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.extend(_process_node(node, level=0))
            
    return definitions

def _process_node(node, level):
    indent = "    " * level
    results = []
    
    # デコレータの取得（@dataclassなど）
    for dec in node.decorator_list:
        if isinstance(dec, ast.Name):
            results.append(f"{indent}@{dec.id}")
        elif isinstance(dec, ast.Call):
            if hasattr(dec.func, 'id'):
                results.append(f"{indent}@{dec.func.id}(...)")
            elif hasattr(dec.func, 'attr'): # @validator.method などの場合
                results.append(f"{indent}@{dec.func.value.id}.{dec.func.attr}(...)")

    # 定義行の作成
    name = node.name
    type_label = "class" if isinstance(node, ast.ClassDef) else "def"
    if isinstance(node, ast.AsyncFunctionDef):
        type_label = "async def"
    
    # 引数情報の簡易取得（詳細すぎると重くなるので簡潔に）
    args_str = "(...)"
    
    results.append(f"{indent}{type_label} {name}{args_str}:")
    
    # Docstringがあれば1行目だけ表示
    doc = ast.get_docstring(node)
    if doc:
        first_line = doc.strip().split('\n')[0]
        if first_line:
            results.append(f"{indent}    \"\"\" {first_line} ... \"\"\"")

    # クラスの場合、内部のメソッドやネストされたクラスを再帰的に取得
    if isinstance(node, ast.ClassDef):
        has_methods = False
        for child in node.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                results.extend(_process_node(child, level + 1))
                has_methods = True
        
        # メソッドがないデータクラスなどの場合、フィールドを表示（型ヒント付き変数）
        if not has_methods:
            for child in node.body:
                if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                    # 型注釈の文字列表現を取得
                    type_hint = _get_type_annotation(child.annotation)
                    results.append(f"{indent}    {child.target.id}: {type_hint}")

    return results

def _get_type_annotation(node):
    """型ヒントのASTノードを文字列に戻す簡易実装"""
    try:
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Subscript): # List[str] など
            value = _get_type_annotation(node.value)
            slice_val = _get_type_annotation(node.slice)
            return f"{value}[{slice_val}]"
        elif isinstance(node, ast.Constant):
            return str(node.value)
        # 複雑なものは省略
        return "..."
    except:
        return "..."

def generate_map():
    # スクリプトがある場所をルートとする
    root_dir = os.path.dirname(os.path.abspath(__file__))
    
    print(f"Generating map from: {root_dir}")
    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as outfile:
        outfile.write(f"# Project Structure & Interface Map\n")
        outfile.write(f"# Generated for AI Context Optimization\n")
        outfile.write(f"================================================\n\n")
        
        file_count = 0
        
        for dirpath, dirnames, filenames in os.walk(root_dir):
            # 除外ディレクトリをリストから削除（探索しない）
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
            
            # ディレクトリヘッダー
            rel_path = os.path.relpath(dirpath, root_dir)
            if rel_path == '.': rel_path = "(root)"
            
            # Pythonファイルのみ処理
            py_files = sorted([f for f in filenames if f.endswith('.py')])
            
            # 表示すべきファイルがあるか確認
            files_to_process = []
            for f in py_files:
                if f in {'pack_code.py', 'generate_map.py', 'test_demo.py'}:
                    continue
                files_to_process.append(f)

            if not files_to_process:
                continue

            outfile.write(f"\n📁 {rel_path}\n")
            
            for filename in files_to_process:
                full_path = os.path.join(dirpath, filename)
                definitions = get_definitions(full_path)
                
                # 定義が見つかったファイル、または空でないファイルのみ記載
                outfile.write(f"  📄 {filename}\n")
                if definitions:
                    for line in definitions:
                        outfile.write(f"    {line}\n")
                else:
                     outfile.write(f"    (No definitions or empty)\n")
                
                file_count += 1

    print(f"完了: {file_count} ファイルを処理しました。")
    print(f"出力先: {os.path.join(root_dir, OUTPUT_FILE)}")

if __name__ == '__main__':
    generate_map()
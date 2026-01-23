import os

# 探索対象の拡張子
TARGET_EXTENSIONS = {'.py', '.md', '.toml'}

# 除外するディレクトリ名
IGNORE_DIRS = {
    '__pycache__', '.git', '.idea', '.vscode', 'venv', 'env', 
    'dist', 'build', '.pytest_cache', 'h_graph.egg-info'
}

OUTPUT_FILE = 'project_context.txt'

def pack_project():
    # スクリプトがある場所をルートとする
    root_dir = os.path.dirname(os.path.abspath(__file__))
    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as outfile:
        outfile.write(f"# Project Context Generated from {os.path.basename(root_dir)}\n\n")
        
        for dirpath, dirnames, filenames in os.walk(root_dir):
            # 除外ディレクトリを探索リストから削除（in-place変更）
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
            
            for filename in filenames:
                ext = os.path.splitext(filename)[1]
                if ext not in TARGET_EXTENSIONS:
                    continue
                    
                # 自分自身（出力ファイルとスクリプト）は除外
                if filename in {OUTPUT_FILE, 'pack_code.py'}:
                    continue

                full_path = os.path.join(dirpath, filename)
                rel_path = os.path.relpath(full_path, root_dir)
                
                # ファイルの区切りとパスを明記
                outfile.write(f"\n{'='*60}\n")
                outfile.write(f"File: {rel_path}\n")
                outfile.write(f"{'='*60}\n\n")
                
                try:
                    with open(full_path, 'r', encoding='utf-8') as infile:
                        outfile.write(infile.read())
                        outfile.write("\n") # ファイル末尾に改行を保証
                except Exception as e:
                    outfile.write(f"# Error reading file: {e}\n")

    print(f"完了しました: {OUTPUT_FILE} に全コードをまとめました。")

if __name__ == '__main__':
    pack_project()
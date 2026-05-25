import shutil
import os
import tempfile

root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
exclude_dirs = {'.git', 'build', 'dist', '__pycache__'}
base_name = os.path.join(root, 'deploy_bundle')

tmp = tempfile.mkdtemp()

for dirpath, dirnames, filenames in os.walk(root):
    rel = os.path.relpath(dirpath, root)
    if rel == '.':
        rel = ''
    # skip excluded top-level dirs
    parts = rel.split(os.sep)
    if parts and parts[0] in exclude_dirs:
        continue

    for f in filenames:
        if f == os.path.basename(base_name) + '.zip':
            continue
        src = os.path.join(dirpath, f)
        dst_dir = os.path.join(tmp, rel)
        os.makedirs(dst_dir, exist_ok=True)
        try:
            shutil.copy2(src, os.path.join(dst_dir, f))
        except Exception:
            pass

shutil.make_archive(base_name, 'zip', tmp)
print('Created', base_name + '.zip')

import os
import sys
import subprocess
import shutil
from pathlib import Path


def build():
    project_dir = Path(__file__).parent
    main_py = project_dir / "main.py"
    
    if not main_py.exists():
        print("错误: 找不到 main.py")
        return False
    
    dist_dir = project_dir / "dist"
    build_dir = project_dir / "build"
    icon_path = project_dir / "app_icon.ico"

    # Note: we do NOT delete dist upfront, so the previous exe stays safe
    # even if a build fails. PyInstaller --clean handles the build folder.
    if build_dir.exists():
        shutil.rmtree(build_dir)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name=MarkdownEditor",
        "--onefile",
        "--windowed",
        "--clean",
        "--noconfirm",
    ]

    # Set the icon if present (ico for exe icon + window icon)
    if icon_path.exists():
        cmd.append(f"--icon={icon_path}")
        # Bundle the ico inside the exe so the window icon also works after packaging
        cmd.append(f"--add-data={icon_path};.")

    cmd += [
        f"--distpath={dist_dir}",
        f"--workpath={build_dir}",
        str(main_py)
    ]
    
    print("开始打包...")
    print("命令:", " ".join(cmd))
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode == 0:
        exe_path = dist_dir / "MarkdownEditor.exe"
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print("\n[OK] 打包成功！")
            print(f"输出文件: {exe_path}")
            print(f"文件大小: {size_mb:.1f} MB")
            return True
        else:
            print("[!] 打包完成但未找到 exe 文件")
            return False
    else:
        print("[!] 打包失败:")
        print(result.stdout)
        print(result.stderr)
        return False


if __name__ == "__main__":
    success = build()
    sys.exit(0 if success else 1)
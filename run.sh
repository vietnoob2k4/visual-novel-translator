#!/bin/sh
set -eu

# Resolve the application folder so this also works from another directory.
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$script_dir"

python_bin=${PYTHON_BIN:-python3}
if ! command -v "$python_bin" >/dev/null 2>&1; then
    printf '%s\n' "Không tìm thấy $python_bin. Hãy cài Python 3.10 trở lên." >&2
    printf '%s\n' 'Ubuntu/Debian: sudo apt install python3 python3-tk' >&2
    exit 1
fi

if ! "$python_bin" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    printf '%s\n' 'Ứng dụng cần Python 3.10 trở lên.' >&2
    exit 1
fi

if ! "$python_bin" -c 'import tkinter' >/dev/null 2>&1; then
    printf '%s\n' 'Python đang chọn chưa có Tkinter.' >&2
    printf '%s\n' 'Ubuntu/Debian: sudo apt install python3-tk' >&2
    printf '%s\n' 'macOS: dùng bản Python có Tcl/Tk hoặc cài gói Tk phù hợp với bản Python đang dùng.' >&2
    printf '%s\n' 'Có thể chọn Python khác bằng: PYTHON_BIN=/đường/dẫn/python3 sh run.sh' >&2
    exit 1
fi

exec "$python_bin" "$script_dir/main.py"

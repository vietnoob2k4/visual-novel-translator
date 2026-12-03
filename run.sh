#!/bin/sh
set -eu

# Resolve the application folder so this also works from another directory.
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$script_dir"

python_bin=${PYTHON_BIN:-python3}

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

as_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        fail 'Cần quyền cài gói hệ thống nhưng không tìm thấy sudo. Hãy nhờ quản trị viên cài Python 3.10+ và Tkinter.'
    fi
}

python_ready() {
    command -v "$python_bin" >/dev/null 2>&1 &&
        "$python_bin" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

need_python=0
need_tk=0
if ! python_ready; then
    if [ -n "${PYTHON_BIN:-}" ]; then
        fail "Python đã chọn ($python_bin) không tồn tại hoặc cũ hơn 3.10. Bỏ PYTHON_BIN để tự cài Python hệ thống."
    fi
    need_python=1
    need_tk=1
elif ! "$python_bin" -c 'import tkinter' >/dev/null 2>&1; then
    need_tk=1
fi

if [ "$need_python" -eq 1 ] || [ "$need_tk" -eq 1 ]; then
    printf '%s\n' 'Đang cài thành phần còn thiếu. Có thể cần mạng và mật khẩu sudo.'
    if [ "$(uname -s)" != 'Linux' ]; then
        fail 'Tự cài hiện hỗ trợ Linux dùng apt-get, dnf hoặc pacman. Trên macOS, hãy cài Python có Tcl/Tk rồi chạy lại.'
    fi

    # Install only missing components, using the system package manager.
    set --
    if command -v apt-get >/dev/null 2>&1; then
        [ "$need_python" -eq 0 ] || set -- "$@" python3
        [ "$need_tk" -eq 0 ] || set -- "$@" python3-tk
        if ! as_root apt-get update || ! as_root apt-get install -y --no-install-recommends "$@"; then
            fail 'Không cài được thư viện qua apt-get. Kiểm tra mạng, quyền sudo và thông báo lỗi bên trên, rồi chạy lại sh run.sh.'
        fi
    elif command -v dnf >/dev/null 2>&1; then
        [ "$need_python" -eq 0 ] || set -- "$@" python3
        [ "$need_tk" -eq 0 ] || set -- "$@" python3-tkinter
        if ! as_root dnf install -y "$@"; then
            fail 'Không cài được thư viện qua dnf. Kiểm tra mạng và quyền sudo, rồi chạy lại sh run.sh.'
        fi
    elif command -v pacman >/dev/null 2>&1; then
        [ "$need_python" -eq 0 ] || set -- "$@" python
        [ "$need_tk" -eq 0 ] || set -- "$@" tk
        if ! as_root pacman -S --needed --noconfirm "$@"; then
            fail 'Không cài được thư viện qua pacman. Kiểm tra mạng và quyền sudo, rồi chạy lại sh run.sh.'
        fi
    else
        fail 'Chưa hỗ trợ trình quản lý gói này. Hãy cài Python 3.10+ và Tkinter bằng công cụ của hệ điều hành.'
    fi
fi

python_ready || fail 'Python vẫn chưa sẵn sàng. Cần Python 3.10 trở lên; hãy kiểm tra bản Python trong PATH hoặc PYTHON_BIN.'
if ! "$python_bin" -c 'import tkinter' >/dev/null 2>&1; then
    fail 'Đã cài gói Tkinter nhưng Python đang chọn vẫn không dùng được. Nếu dùng Python tự cài hoặc môi trường ảo, hãy thử: PYTHON_BIN=/usr/bin/python3 sh run.sh'
fi

exec "$python_bin" "$script_dir/main.py"

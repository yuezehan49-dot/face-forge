#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1
unset PYTHONHOME PYTHONPATH

# Only a desktop launch or --setup may provision a runtime.
fetch_python() (
    set -e
    case "$(uname -m)" in
        arm64) arch=aarch64; digest=8f49cf65aeaf5f9e412ba809c8fd298bdd062e51995dcbe68fc566d70495ead4 ;;
        x86_64) arch=x86_64; digest=b97d29d167d50b9e266b853edfcf8a2ff7923fb063cdf72c7e8f62e4ea9fc2f6 ;;
        *) return 1 ;;
    esac
    echo '正在为幻颜下载 Python 3.12… / Downloading Python 3.12 for FaceForge…'
    tmp="$(mktemp -d .faceforge-python.XXXXXXXX)" || return 1
    trap 'rm -rf -- "$tmp"' EXIT
    /usr/bin/curl --fail --location --proto '=https' --retry 2 --connect-timeout 20 --progress-bar \
        "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-${arch}-apple-darwin-install_only.tar.gz" -o "$tmp/python.tar.gz" || return 1
    echo "$digest  $tmp/python.tar.gz" | /usr/bin/shasum -a 256 -c - || return 1
    /usr/bin/tar -xzf "$tmp/python.tar.gz" -C "$tmp" || return 1
    mkdir .faceforge-runtime || return 1
    mv "$tmp/python" .faceforge-runtime/python
)

launch() {
    local py="" candidate
    for candidate in .venv/bin/python .faceforge-runtime/python/bin/python3.12 \
        "${commands[python3.12]}" /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 \
        /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 "$HOME/.local/bin/python3.12"; do
        if [[ -x "$candidate" && -f "$candidate" ]]; then
            py="$candidate"
            break
        fi
    done
    if (( $# )) && [[ "$1" != --setup ]]; then
        if [[ -z "$py" ]]; then
            echo '请先双击「启动幻颜」完成安装。 / Launch FaceForge once to set it up.'
            return 1
        fi
        "$py" run.py "$@"
        return $?
    fi
    if [[ ! -x .venv/bin/python && "$1" != --setup ]]; then
        echo '首次启动会按需下载 Python、依赖和视频工具到项目目录，然后启动并准备模型。'
        echo 'First run downloads missing Python, dependencies and video tools locally, then starts FaceForge and prepares models.'
        read -r 'answer?按回车继续，输入 n 取消 / Press Return to continue or n to cancel ' || return 1
        [[ -z "$answer" || "$answer" == [yY] ]] || return 0
    fi
    if [[ -z "$py" ]]; then
        fetch_python || return 1
        py=.faceforge-runtime/python/bin/python3.12
    fi
    if [[ "$1" == --setup ]]; then
        "$py" setup_faceforge.py
        return $?
    fi
    "$py" setup_faceforge.py --startup || return $?
    echo '正在启动幻颜… / Starting FaceForge…'
    .venv/bin/python run.py
}

launch "$@"
result=$?
if (( result != 0 && $# == 0 )); then
    echo '请查看上方提示和 README.md。 / See the message above and README.en.md.'
    if [[ -t 0 ]]; then
        read -r '?按回车键关闭窗口 / Press Return to close '
    fi
fi
exit "$result"

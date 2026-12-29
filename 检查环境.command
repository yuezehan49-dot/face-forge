#!/bin/zsh
cd "$(dirname "$0")" || exit 1
/bin/zsh ./启动幻颜.command --check "$@"
result=$?
if [[ -t 0 ]]; then
    read -r "?按回车键关闭窗口 / Press Return to close "
fi
exit "$result"

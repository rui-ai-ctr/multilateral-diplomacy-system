#!/bin/bash
# 谷歌云虚拟机的启动脚本（元数据 startup-script）。首次开机时部署，之后开机由 Docker 自动拉起
set -euo pipefail
dir=/opt/diplomacy
[ -f $dir/deploy/accounts.txt ] && exit 0
command -v git >/dev/null || { apt-get update -q; apt-get install -yq git; }
[ -d $dir/.git ] || git clone --depth 1 -b cloud-deploy https://github.com/rui-ai-ctr/multilateral-diplomacy-system $dir
bash $dir/deploy/setup.sh

#!/usr/bin/env bash
# 在全新的 Debian/Ubuntu 服务器上以 root 运行；可重复运行，不会清空数据或改动已有密码。
#   bash deploy/setup.sh [网址主机名]     不填则用 <公网IP>.sslip.io
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v docker >/dev/null; then
  . /etc/os-release
  apt-get update -q
  apt-get install -yq ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID $VERSION_CODENAME stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

# 小内存机器构建前端时容易内存不足，补 2 GB 交换空间
if [ "$(awk '/MemTotal/{print $2}' /proc/meminfo)" -lt 3500000 ] && [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

random() { head -c 64 /dev/urandom | base64 | tr -dc 'A-HJ-NP-Za-km-z2-9' | head -c "$1"; }

umask 077
if [ ! -f .env ]; then
  host="${1:-}"
  if [ -z "$host" ]; then
    ip=$(curl -fsS -H 'Metadata-Flavor: Google' \
      http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip)
    host="${ip//./-}.sslip.io"
  fi
  cat > .env <<ENV
SITE_ADDRESS=$host
MYSQL_ROOT_PASSWORD=$(random 28)
MYSQL_PASSWORD=$(random 28)
JWT_SECRET_KEY=$(random 48)
ENV
fi

docker compose build
docker compose up -d --wait db backend

# 换掉仓库里公开的演示密码之后，才对外开放网页
if [ ! -f accounts.txt ]; then
  export NEW_PASSWORD_ADMIN="$(random 14)" NEW_PASSWORD_DIPLOMAT="$(random 14)" NEW_PASSWORD_ANALYST="$(random 14)"
  docker compose exec -T -e NEW_PASSWORD_ADMIN -e NEW_PASSWORD_DIPLOMAT -e NEW_PASSWORD_ANALYST backend python - < set_passwords.py
  printf '%s\n' "网址      https://$(sed -n 's/^SITE_ADDRESS=//p' .env)" \
    "admin     $NEW_PASSWORD_ADMIN" "diplomat  $NEW_PASSWORD_DIPLOMAT" "analyst   $NEW_PASSWORD_ANALYST" > accounts.txt.tmp
  mv accounts.txt.tmp accounts.txt
fi

docker compose up -d
echo "部署完成：https://$(sed -n 's/^SITE_ADDRESS=//p' .env)"
echo "账号密码保存在 $PWD/accounts.txt"

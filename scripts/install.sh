#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

SUDO=sudo
[ "$(id -u)" -eq 0 ] && SUDO=""
GENERATED_PASSWORD=""
PASSWORD=""
GPU=none
USER_NAME=$(id -un)

say() {
  printf '\n==> %s\n' "$*"
}

note() {
  printf '    %s\n' "$*"
}

fail() {
  printf '\nERRO: %s\n' "$*" >&2
  exit 1
}

ask() {
  printf '%s [%s]: ' "$1" "$2" >&2
  read -r answer || answer=""
  printf '%s' "${answer:-$2}"
}

random_hex() {
  head -c "$1" /dev/urandom | od -An -tx1 | tr -d ' \n'
}

is_wsl() {
  grep -qi microsoft /proc/version 2>/dev/null
}

distro() {
  . /etc/os-release
  case " ${ID:-} ${ID_LIKE:-} " in
    *" fedora "* | *" rhel "*) echo fedora ;;
    *" debian "* | *" ubuntu "*) echo debian ;;
    *) echo "${ID:-desconhecida}" ;;
  esac
}

runs_systemd() {
  [ "$(ps -p 1 -o comm= 2>/dev/null)" = systemd ]
}

uses_podman() {
  docker --version 2>/dev/null | grep -qi podman
}

install_packages() {
  case "$(distro)" in
    fedora) $SUDO dnf install -y "$@" ;;
    debian) $SUDO apt-get update -qq && $SUDO apt-get install -y "$@" ;;
  esac
}

install_docker_on_debian() {
  . /etc/os-release
  repository=debian
  case " $ID ${ID_LIKE:-} " in *" ubuntu "*) repository=ubuntu ;; esac
  codename=${UBUNTU_CODENAME:-$VERSION_CODENAME}
  if [ "$repository" = debian ]; then codename=$VERSION_CODENAME; fi
  install_packages ca-certificates curl
  $SUDO install -m 0755 -d /etc/apt/keyrings
  $SUDO curl -fsSL "https://download.docker.com/linux/$repository/gpg" -o /etc/apt/keyrings/docker.asc
  $SUDO chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$repository $codename stable" \
    | $SUDO tee /etc/apt/sources.list.d/docker.list >/dev/null
  install_packages docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  $SUDO systemctl enable --now docker
}

setup_engine() {
  say "Motor de containers"
  if is_wsl && ! runs_systemd; then
    fail "o WSL está sem o systemd. Acrescente [boot] e systemd=true ao /etc/wsl.conf, rode wsl --shutdown no \
Windows e rode ./studio install de novo."
  fi
  if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
    case "$(distro)" in
      fedora) install_packages podman podman-compose podman-docker curl ;;
      debian) install_docker_on_debian ;;
      *) fail "distribuição não suportada ($(distro)). Instale Docker com compose, ou Podman com podman-compose e \
podman-docker, e rode de novo." ;;
    esac
  fi
  if ! docker info >/dev/null 2>&1; then
    if uses_podman; then
      fail "o docker não responde (docker info). Confira se o Podman funciona (podman info)."
    fi
    $SUDO usermod -aG docker "$USER_NAME"
    fail "seu usuário entrou no grupo docker. Saia e entre de novo na sessão (ou rode newgrp docker) e rode \
./studio install outra vez."
  fi
  note "$(docker --version)"
  if uses_podman; then
    systemctl --user enable podman-restart.service >/dev/null 2>&1 || true
    $SUDO loginctl enable-linger "$USER_NAME"
    note "Os containers voltam sozinhos no boot (podman-restart e linger)."
  fi
  command -v curl >/dev/null 2>&1 || install_packages curl
}

has_nvidia_card() {
  command -v lspci >/dev/null 2>&1 && lspci | grep -qi nvidia
}

install_nvidia_toolkit() {
  if ! command -v nvidia-ctk >/dev/null 2>&1; then
    case "$(distro)" in
      fedora)
        curl -fsSL https://nvidia.github.io/libnvidia-container/stable/rpm/nvidia-container-toolkit.repo \
          | $SUDO tee /etc/yum.repos.d/nvidia-container-toolkit.repo >/dev/null
        install_packages nvidia-container-toolkit
        ;;
      debian)
        install_packages gnupg
        curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
          | $SUDO gpg --batch --yes --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
        curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
          | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
          | $SUDO tee /etc/apt/sources.list.d/nvidia-container-toolkit.list >/dev/null
        install_packages nvidia-container-toolkit
        ;;
    esac
  fi
  if uses_podman; then
    $SUDO rm -f /etc/cdi/nvidia.yaml
    $SUDO systemctl enable --now nvidia-cdi-refresh.path >/dev/null 2>&1
    $SUDO systemctl enable nvidia-cdi-refresh.service >/dev/null 2>&1
    $SUDO systemctl restart nvidia-cdi-refresh.service
  else
    $SUDO nvidia-ctk runtime configure --runtime=docker >/dev/null
    $SUDO systemctl restart docker
  fi
}

gpu_reaches_containers() {
  if uses_podman; then
    docker run --rm --device nvidia.com/gpu=all --security-opt=label=disable docker.io/library/ubuntu:24.04 \
      nvidia-smi -L >/dev/null 2>&1
  else
    docker run --rm --gpus all docker.io/library/ubuntu:24.04 nvidia-smi -L >/dev/null 2>&1
  fi
}

nvidia_smi() {
  if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi "$@"
  elif [ -x /usr/lib/wsl/lib/nvidia-smi ]; then
    /usr/lib/wsl/lib/nvidia-smi "$@"
  else
    return 1
  fi
}

setup_gpu() {
  say "GPU"
  if ! nvidia_smi -L >/dev/null 2>&1; then
    if has_nvidia_card; then
      note "Placa NVIDIA encontrada, mas sem o driver da NVIDIA. O studio sobe sem GPU (transcrição desligada)."
      note "Instale o driver da sua distribuição (com Secure Boot, ele pede para aprovar uma chave no boot) e rode"
      note "./studio install de novo para ligar a GPU."
    else
      note "Sem GPU NVIDIA: a transcrição fica desligada e o recorte roda na CPU."
    fi
    return
  fi
  note "$(nvidia_smi --query-gpu=name,memory.total --format=csv,noheader | head -n 1)"
  install_nvidia_toolkit
  if gpu_reaches_containers; then
    GPU=nvidia
    note "A GPU chega aos containers: o studio usa a GPU."
  else
    note "A GPU não chegou ao container de teste: o studio sobe sem GPU (transcrição desligada)."
    if is_wsl; then
      note "Confira o driver da NVIDIA no Windows."
    fi
  fi
}

absolute_path() {
  case "$1" in
    "~") printf '%s' "$HOME" ;;
    "~/"*) printf '%s/%s' "$HOME" "${1#\~/}" ;;
    /*) printf '%s' "$1" ;;
    *) printf '%s/%s' "$PWD" "$1" ;;
  esac
}

choose_folder() {
  while true; do
    folder=$(absolute_path "$(ask "$1" "$2")")
    case "$folder" in
      /mnt/[a-z] | /mnt/[a-z]/*)
        if is_wsl; then
          echo "    Essa pasta é um disco do Windows (NTFS). Escolha uma pasta dentro do Linux." >&2
          continue
        fi
        ;;
    esac
    if ! mkdir -p "$folder" 2>/dev/null; then
      echo "    Não deu para criar $folder." >&2
      continue
    fi
    case "$(stat -f -c %T "$folder")" in
      v9fs | 9p | fuseblk | vfat | msdos | exfat | ntfs*)
        echo "    Essa pasta está num disco sem permissões de Linux (NTFS, FAT, exFAT). Escolha outra." >&2
        continue
        ;;
    esac
    printf '%s' "$folder"
    return
  done
}

set_value() {
  awk -v key="$1" -v value="$2" 'BEGIN { FS = OFS = "=" } $1 == key { $0 = key "=" value } { print }' .env.new \
    > .env.next
  mv .env.next .env.new
}

detect_timezone() {
  zone=$(timedatectl show -p Timezone --value 2>/dev/null || true)
  [ -n "$zone" ] || zone=$(cat /etc/timezone 2>/dev/null || true)
  printf '%s' "${zone:-UTC}"
}

ask_password() {
  printf 'Senha da página do studio (Enter gera uma): ' >&2
  stty -echo 2>/dev/null || true
  read -r PASSWORD || PASSWORD=""
  stty echo 2>/dev/null || true
  printf '\n' >&2
  if [ -z "$PASSWORD" ]; then
    PASSWORD=$(random_hex 9)
    GENERATED_PASSWORD=$PASSWORD
  fi
}

create_env() {
  say "Configuração (.env)"
  cp .env.example .env.new
  ask_password
  set_value STUDIO_PASSWORD "$PASSWORD"
  set_value STUDIO_PORT "$(ask "Porta da página" 8080)"
  set_value S3_DATA_DIR "$(choose_folder "Pasta dos arquivos do studio (S3)" "~/astroverso-studio/storage")"
  set_value BACKUP_DIR "$(choose_folder "Pasta dos backups diários do banco" "~/astroverso-studio/backups/db")"
  set_value TZ "$(detect_timezone)"
  set_value SECRET_KEY "$(random_hex 32)"
  set_value DATABASE_PASSWORD "$(random_hex 16)"
  set_value S3_ACCESS_KEY "$(random_hex 10)"
  set_value S3_SECRET_KEY "$(random_hex 20)"
  set_value STUDIO_GPU "$GPU"
  mv .env.new .env
  chmod 600 .env
  note "Criado o .env com senhas aleatórias (fica só nesta máquina)."
}

complete_env() {
  say "Configuração (.env)"
  note "O .env já existe e fica como está."
  while IFS= read -r line; do
    key=${line%%=*}
    case "$line" in "" | "#"*) continue ;; esac
    if ! grep -q "^$key=" .env; then
      printf '%s\n' "$line" >> .env
      note "Acrescentado do .env.example: $line"
    fi
  done < .env.example
  if grep -q "=toBeModified$" .env; then
    fail "o .env ainda tem valores toBeModified. Troque-os e rode de novo."
  fi
  cp .env .env.new
  set_value STUDIO_GPU "$GPU"
  mv .env.new .env
  note "STUDIO_GPU=$GPU"
}

env_value() {
  sed -n "s/^$1=//p" .env | tail -n 1
}

wait_for_health() {
  port=$(env_value STUDIO_PORT)
  attempts=0
  until [ "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/health" || true)" = 200 ]; do
    attempts=$((attempts + 1))
    [ "$attempts" -le 180 ] || fail "o app não respondeu em 15 minutos. Veja ./studio logs."
    sleep 5
  done
}

check_storage() {
  docker exec astroverso-studio python -c "
from app.config import settings
from app.dependencies import storage_client
client, bucket = storage_client(), settings().s3_bucket
client.put_object(Bucket=bucket, Key='.install-check', Body=b'ok')
client.delete_object(Bucket=bucket, Key='.install-check')
" >/dev/null || fail "o app subiu, mas não conseguiu gravar no S3. Veja ./studio logs."
}

start_studio() {
  say "Subindo o studio (a primeira vez baixa e monta as imagens; pode levar vários minutos)"
  sh ./studio start
  wait_for_health
  check_storage
  note "App no ar, banco e S3 respondendo."
}

finish() {
  port=$(env_value STUDIO_PORT)
  address=$(hostname -I 2>/dev/null | awk '{ print $1 }')
  say "Pronto"
  note "Página: http://localhost:$port${address:+ (na rede: http://$address:$port)}"
  if [ -n "$GENERATED_PASSWORD" ]; then
    note "Senha gerada: $GENERATED_PASSWORD (guarde no seu gerenciador de senhas; também está no .env)"
  fi
  note "Arquivos: $(env_value S3_DATA_DIR) · Backups do banco: $(env_value BACKUP_DIR)"
  note "Depois do login, preencha as Configurações, a começar pela chave da Anthropic."
  if is_wsl; then
    note "No WSL2, o studio só volta no boot se o Windows ligar a distro e o WSL não a desligar por ociosidade."
    note "Veja \"WSL2\" na instalação do README."
  fi
}

[ -f /etc/os-release ] || fail "sistema sem /etc/os-release: o instalador é para Linux (ou WSL2)."
say "Astroverso Studio: $(distro)$(is_wsl && echo ' no WSL2' || true)"
setup_engine
setup_gpu
if [ -f .env ]; then
  complete_env
else
  create_env
fi
start_studio
finish

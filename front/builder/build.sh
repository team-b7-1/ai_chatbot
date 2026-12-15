#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: bash builder/build.sh [web|linux|windows|macos|android|ios]\n'
  printf 'Optional: GAME_API_ORIGIN=https://your-fastapi-host\n'
}

if (( $# > 1 )); then
  usage >&2
  exit 2
fi

target=${1:-}
if [[ -z $target ]]; then
  if [[ ! -t 0 ]]; then
    usage >&2
    exit 2
  fi
  printf '1) Linux\n2) Windows\n3) macOS\n4) Android\n5) iOS\n6) Web\n'
  read -r -p 'Build target: ' target
fi

case "$target" in
  1|linux) target=linux ;;
  2|windows) target=windows ;;
  3|macos) target=macos ;;
  4|android|apk) target=apk ;;
  5|ios) target=ios ;;
  6|web) target=web ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
host=$(uname -s)
platform=$target
if [[ $target == apk ]]; then
  platform=android
fi

# Flutter expects the selected platform next to pubspec.yaml.
workspace="$(cd .. && pwd -P)/build/projects/$platform"
for source in ../lib ../assets "$platform"; do
  if [[ ! -d $source ]]; then
    printf 'Missing source: %s\n' "$source" >&2
    exit 1
  fi
done
mkdir -p "$workspace"
if [[ $(cd "$workspace" && pwd -P) != "$workspace" ]]; then
  printf 'Unexpected build directory: %s\n' "$workspace" >&2
  exit 1
fi
cp ../pubspec.yaml ../pubspec.lock "$workspace/"
for source in ../lib ../assets "$platform"; do
  destination="$workspace/${source##*/}"
  if [[ -d $destination ]]; then
    rm -rf -- "$destination"
  fi
  cp -R "$source" "$destination"
done
cd "$workspace"

if [[ $target == windows && $host == Linux ]] &&
    command -v wslpath >/dev/null && command -v powershell.exe >/dev/null; then
  export NATIVE_BUILD_DIR
  NATIVE_BUILD_DIR=$(wslpath -w "$PWD")
  export GAME_API_ORIGIN="${GAME_API_ORIGIN:-}"
  export WSLENV="${WSLENV:+$WSLENV:}NATIVE_BUILD_DIR/w:GAME_API_ORIGIN/w"
  exec powershell.exe -NoProfile -Command '
    $ErrorActionPreference = "Stop"
    Set-Location -LiteralPath $env:NATIVE_BUILD_DIR
    $flutter = Get-Command flutter.bat -ErrorAction SilentlyContinue
    if (!$flutter) { throw "Add the Windows Flutter SDK bin directory to Windows PATH." }
    $buildArgs = @("build", "windows")
    if ($env:GAME_API_ORIGIN) {
      $buildArgs += "--dart-define=GAME_API_ORIGIN=$env:GAME_API_ORIGIN"
    }
    & $flutter.Source @buildArgs
    exit $LASTEXITCODE
  '
fi

case "$target:$host" in
  web:*|linux:Linux|windows:MINGW*|windows:MSYS*|windows:CYGWIN*|macos:Darwin|ios:Darwin|apk:*) ;;
  *)
    printf 'Cannot build %s on %s. Use its native build host.\n' "$target" "$host" >&2
    exit 1
    ;;
esac

if ! command -v flutter >/dev/null; then
  printf 'Add the Flutter SDK bin directory to PATH.\n' >&2
  exit 1
fi

build_args=(build "$target")
if [[ $target == web ]]; then
  build_args+=(--release "--output=$workspace/../../web" "--dart-define=LOCAL_GAME_API=${LOCAL_GAME_API:-false}")
fi
if [[ -n ${GAME_API_ORIGIN:-} ]]; then
  build_args+=("--dart-define=GAME_API_ORIGIN=$GAME_API_ORIGIN")
fi
exec flutter "${build_args[@]}"

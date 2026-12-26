#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd -P)
sandbox=$(mktemp -d)
trap 'rm -rf -- "$sandbox"' EXIT
export HOME="$sandbox/home"
src=$sandbox/src
mkdir -p "$src" "$HOME/.ssh" "$HOME/.local/share/m3pod/checkpoints" "$HOME/.config/m3pod"
cp -R "$repo"/{install.sh,uninstall.sh,m3pod.py,systemd,quadlet} "$src/"
cd "$src"
keep=("$HOME/.ssh/id_test" "$HOME/.local/share/m3pod/checkpoints/keep.tar.gz" "$HOME/.config/m3pod/router.env")
for file in "${keep[@]}"; do printf 'keep %s\n' "$file" > "$file"; done
sha256sum "${keep[@]}" > "$sandbox/checksums"
units=$HOME/.config/systemd/user
quad=$HOME/.config/containers/systemd/m3pod-worker@.container
cli=$HOME/.local/bin/m3pod
bash install.sh --dry-run
[[ ! -e $HOME/.local/bin && ! -e $units && ! -e $HOME/.config/containers ]]
bash install.sh
bash install.sh
[[ -L $cli && -L $quad ]]
cmp "$cli" install.sh
cmp "$quad" quadlet/m3pod-worker@.container
grep -Fx "ExecStart=\"$cli\" router --port 18443" "$units/m3pod-router.service"
grep -Fx "ExecStart=\"$cli\" mcp --http --port 18444" "$units/m3pod-mcp.service"
if [[ $(uname -s) == Linux ]]; then
    "$cli" --help >/dev/null
else
    printf '%s\n' '#!/usr/bin/env bash' 'exec python "$@"' > "$sandbox/python3"
    chmod u+x "$sandbox/python3"
    PATH="$sandbox:$PATH" bash "$cli" --help >/dev/null
fi
bash uninstall.sh
for file in "$cli" "$units"/m3pod-{router,mcp}.service "$quad"; do
    [[ ! -e $file && ! -L $file ]]
done
printf 'existing\n' > "$cli"
if bash install.sh; then exit 1; fi
bash uninstall.sh
grep -Fx existing "$cli"
prefix="$HOME/custom bin"
bash install.sh --prefix "$prefix"
[[ -L $prefix/bin/m3pod ]]
printf '# edited\n' >> "$units/m3pod-router.service"
bash uninstall.sh --prefix "$prefix"
grep -Fx '# edited' "$units/m3pod-router.service"
[[ ! -L $prefix/bin/m3pod && ! -L $quad && ! -e $units/m3pod-mcp.service ]]
sha256sum -c "$sandbox/checksums"

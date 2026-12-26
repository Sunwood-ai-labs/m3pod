#!/usr/bin/env bash
set -euo pipefail

# The installed symlink invokes this launcher. Resolve it before locating Python.
if [[ ${BASH_SOURCE[0]##*/} == m3pod ]]; then
    launcher=$(readlink -f -- "${BASH_SOURCE[0]}")
    exec python3 "${launcher%/*}/m3pod.py" "$@"
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
prefix=${HOME:?}/.local
dry=0
remove=0
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
    [[ ${BASH_SOURCE[1]:-} == */uninstall.sh || ${BASH_SOURCE[1]:-} == uninstall.sh ]] || return 2
    remove=1
fi
usage() { echo "Usage: $0 [--dry-run] [--prefix DIR]"; }
while (( $# )); do
    case $1 in
        --dry-run) dry=1 ;;
        --prefix) shift; prefix=${1:?missing prefix} ;;
        --prefix=*) prefix=${1#*=} ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
    shift
done
[[ $prefix == /* && $HOME == /* ]] || { echo "Absolute paths required" >&2; exit 2; }
prefix=${prefix%/}
cli=$prefix/bin/m3pod
units=$HOME/.config/systemd/user
quad=$HOME/.config/containers/systemd/m3pod-worker@.container
paths=("$cli" "$units/m3pod-router.service" "$units/m3pod-mcp.service" "$quad")

# Quote custom paths for systemd's command line and specifier expansion.
render() {
    local line path=$cli
    path=${path//\\/\\\\}
    path=${path//\"/\\\"}
    path=${path//%/%%}
    path=${path//\$/\$\$}
    printf '# Installed by m3pod from %q\n' "$root"
    while IFS= read -r line; do
        if [[ $line == ExecStart=* ]]; then
            printf 'ExecStart="%s"%s\n' "$path" "${line#*m3pod\"}"
        else
            printf '%s\n' "$line"
        fi
    done < "$root/systemd/${1##*/}"
}

target() {
    if [[ $1 == "$cli" ]]; then printf '%s' "$root/install.sh"
    else printf '%s' "$root/quadlet/${quad##*/}"; fi
}
owned() {
    if [[ $1 == "$cli" || $1 == "$quad" ]]; then
        [[ -L $1 && $(readlink -- "$1") == "$(target "$1")" ]]
    else
        [[ -f $1 && ! -L $1 ]] && render "$1" | cmp -s - "$1"
    fi
}

if (( ! remove )); then
    [[ $cli != *$'\n'* && $cli != *$'\r'* ]] || exit 2
    for path in "${paths[@]}"; do
        if [[ -e $path || -L $path ]] && ! owned "$path"; then
            echo "Refusing to overwrite $path" >&2
            exit 1
        fi
    done
    if [[ ! -x $root/install.sh ]]; then
        echo "Make launcher executable: $root/install.sh"
        (( dry )) || chmod u+x "$root/install.sh"
    fi
fi

for path in "${paths[@]}"; do
    if (( remove )); then
        if owned "$path"; then
            echo "Remove $path"
            (( dry )) || unlink -- "$path"
        elif [[ -e $path || -L $path ]]; then
            echo "Preserving $path" >&2
        fi
    elif ! owned "$path"; then
        echo "Install $path"
        (( dry )) && continue
        mkdir -p -- "${path%/*}"
        if [[ $path == "$cli" || $path == "$quad" ]]; then
            ln -sT -- "$(target "$path")" "$path"
        else
            tmp=$(mktemp "$units/.m3pod.XXXXXXXX")
            trap 'unlink -- "$tmp"' EXIT
            render "$path" > "$tmp"
            ln -T -- "$tmp" "$path"
            unlink -- "$tmp"
            trap - EXIT
        fi
    fi
done
echo 'To refresh user services, run systemctl --user daemon-reload'

#!/usr/bin/env bash
# Separate, experimental build directory. Never re-use the release checkout.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
export ICE_PL_DIR="$root/core-build/.work/portablelinux-native-sync"
cmd="${1:-setup}"
case "$cmd" in
 setup|prep|part|all|sources|verify|package) ;;
 *) echo "Use setup, prep, part, all, sources, verify or package" >&2; exit 2 ;;
esac
uc="$ICE_PL_DIR/ungoogled-chromium"
src="$ICE_PL_DIR/build/src"
checker="$root/core-build/tools/check-linux-sync.py"
if [[ -L "$ICE_PL_DIR" || -L "$uc" || -L "$src" || ( -d "$src" && ! -f "$uc/.ice-sync-v2" ) ]]; then
 echo "Refusing an existing non-Sync build or a linked checkout" >&2; exit 1
fi
if [[ "$cmd" == verify || "$cmd" == package || "$cmd" == part ]]; then
 [[ -f "$uc/.ice-sync-v2" && -f "$src/out/Default/build.ninja" ]] || {
    echo 'Run native-sync.sh prep or all first.' >&2; exit 1
 }
fi
extra="$(python3 "$checker" --targets)"
linux_targets=(
    ../../components/safe_browsing/core/browser/db/v4_update_protocol_manager.cc^
    ../../components/device_signals/core/browser/browser_utils.cc^
    ../../chrome/browser/enterprise/signals/context_info_fetcher.cc^
)
export ICE_CHECK_TARGETS="${ICE_CHECK_TARGETS:-} $extra ${linux_targets[*]}"
if [[ "$cmd" != verify && "$cmd" != package ]]; then
 bash "$root/core-build/build.sh" setup
fi
python3 "$root/core-build/tools/prepare-native-sync.py" --linux "$uc"
case "$cmd" in
 setup) exit 0 ;;
 sources) exec bash "$root/core-build/build.sh" sources ;;
 prep|all)
    bash "$root/core-build/build.sh" "$cmd"
    if [[ "$cmd" == prep ]]; then exec python3 "$checker" "$src"; fi ;;
 part)
    python3 "$checker" "$src"
    exec bash "$root/core-build/build.sh" part ;;
esac
python3 "$checker" "$src" --built
if [[ "$cmd" == package ]]; then
 export ICE_DEB_VERSION="${ICE_DEB_VERSION:-156.0.8078.79-1~ice.sync1}"
 exec bash "$root/core-build/package-deb.sh" --dest "$root/dist/native-sync"
fi

#!/usr/bin/env bash
# All callers serialize publication for the same release tag.
set -euo pipefail
# gh must retain repository context after changing to the temporary directory.
export GH_REPO="${GH_REPO:-${GITHUB_REPOSITORY:?Set GITHUB_REPOSITORY}}"
version="${RELEASE_VERSION:?Set RELEASE_VERSION}"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
tag="v$version"
title="StudyTutor v$version"
mode="${1:?migrate or publish}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/assets" "$work/verify"
mac="StudyTutor-v$version-macOS-arm64.zip"
win="StudyTutor-v$version-Windows-x64.exe"
exists() { gh release view "$1" >/dev/null 2>&1; }
names() { gh release view "$1" --json assets --jq '.assets[].name'; }
has() { names "$1" | grep -Fxq "$2"; }
download() { gh release download "$1" --pattern "$2" --dir "$3" --clobber; }

if exists "$tag"; then
  for asset in "$mac" "$win"; do
    if has "$tag" "$asset"; then download "$tag" "$asset" "$work/assets"; fi
  done
fi

if [[ "$mode" == migrate ]]; then
  [[ "$version" == 0.6.0 ]] || exit 0
  if ! exists "$tag-macos-arm64" && ! exists "$tag-windows-x64" && [[ -s "$work/assets/$mac" && -s "$work/assets/$win" ]] && ! has "$tag" StudyTutor-macOS-arm64.zip && ! has "$tag" StudyTutor-Windows-x64.exe; then
    echo "Legacy releases already consolidated."
    exit 0
  fi
  for platform in macos-arm64 windows-x64; do
    if [[ "$platform" == macos-arm64 ]]; then old=StudyTutor-macOS-arm64.zip; new="$mac"; else old=StudyTutor-Windows-x64.exe; new="$win"; fi
    legacy="$tag-$platform"
    if exists "$legacy"; then
      mkdir "$work/$platform"
      download "$legacy" "$old" "$work/$platform"
      download "$legacy" SHA256SUMS.txt "$work/$platform"
      (cd "$work/$platform"; sha256sum --strict -c SHA256SUMS.txt)
      cp "$work/$platform/$old" "$work/assets/$new"
    elif [[ ! -s "$work/assets/$new" ]] && exists "$tag" && has "$tag" "$old"; then
      mkdir "$work/$platform"
      download "$tag" "$old" "$work/$platform"
      cp "$work/$platform/$old" "$work/assets/$new"
    fi
  done
elif [[ "$mode" == publish ]]; then
  platform="${2:?platform}"
  case "$platform" in
    macos-arm64) new="$mac";;
    windows-x64) new="$win";;
    *) exit 2;;
  esac
  cp "${3:?installer path}" "$work/assets/$new"
else
  exit 2
fi
cd "$work/assets"
shopt -s nullglob
assets=(StudyTutor-v"$version"-*)
if ((${#assets[@]} == 0)); then exit 0; fi
for asset in "${assets[@]}"; do test -s "$asset"; done
sha256sum "${assets[@]}" > SHA256SUMS.txt
{
  echo "## Установщики / Installers"
  echo
  if [[ -s "$mac" ]]; then echo "- macOS Apple Silicon (M1–M5): $mac — сборка и CI пройдены."; fi
  if [[ -s "$win" ]]; then echo "- Windows x64 (Intel / AMD): $win — сборка, нативный запуск и вход администратора проверены в CI."; fi
  echo
  echo "Без Docker, WSL и виртуализации. Русский / English. Для Qwen3.5 4B рекомендуется 16 ГБ RAM."
  echo
  echo "SHA256SUMS.txt — контрольные суммы установщиков. Предварительный релиз: реальная генерация LLM и родительские ограничения требуют проверки на физических устройствах. Windows EXE без коммерческой подписи; macOS APP без нотариализации."
} > "$work/notes.md"
if ! exists "$tag"; then
  gh release create "$tag" "${assets[@]}" SHA256SUMS.txt --target "$GITHUB_SHA" --prerelease --title "$title" --notes-file "$work/notes.md"
else
  if [[ "$mode" == publish ]]; then
    gh release upload "$tag" "$new" SHA256SUMS.txt --clobber
  else
    gh release upload "$tag" "${assets[@]}" SHA256SUMS.txt --clobber
  fi
  gh release edit "$tag" --title "$title" --notes-file "$work/notes.md" --prerelease
fi
for asset in "${assets[@]}" SHA256SUMS.txt; do
  download "$tag" "$asset" "$work/verify"
  cmp "$asset" "$work/verify/$asset"
done
(cd "$work/verify"; sha256sum --strict -c SHA256SUMS.txt)

if [[ "$mode" == migrate && -s "$work/verify/$mac" && -s "$work/verify/$win" ]]; then
  for platform in macos-arm64 windows-x64; do
    if [[ "$platform" == macos-arm64 ]]; then old=StudyTutor-macOS-arm64.zip; else old=StudyTutor-Windows-x64.exe; fi
    if has "$tag" "$old"; then gh release delete-asset "$tag" "$old" --yes; fi
    if exists "$tag-$platform"; then gh release delete "$tag-$platform" --yes; fi
  done
fi
gh release view "$tag" --json name,tagName,url,assets --jq '{name,tagName,url,assets:[.assets[].name]}'

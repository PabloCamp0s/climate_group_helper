#!/usr/bin/env bash
# Fusiona una versión oficial en la rama actual y deja la versión <oficial>.1 en el manifest.
# Uso: merge-upstream.sh <etiqueta>. Sale con 3 si hay conflictos (los nombra en $REASON_FILE).
set -euo pipefail
tag="$1"
manifest=custom_components/climate_group_helper/manifest.json
reason_file="${REASON_FILE:-/dev/null}"

git merge --no-ff --no-commit "refs/tags/$tag" || true

# El fork solo cambia la versión en el manifest: vale siempre el oficial.
git checkout "refs/tags/$tag" -- "$manifest"
conflicts=$(git diff --name-only --diff-filter=U)
if [ -n "$conflicts" ]; then
  echo "El arreglo no se fusiona limpio con $tag. Ficheros en conflicto: $(echo $conflicts)" | tee "$reason_file"
  git merge --abort
  exit 3
fi

sed -E -i "s/(\"version\": \")[^\"]+/\1$tag.1/" "$manifest"
python3 -c "import json,sys; sys.exit(json.load(open('$manifest'))['version'] != '$tag.1')"
git add "$manifest"
git diff --cached --quiet && [ ! -f "$(git rev-parse --git-dir)/MERGE_HEAD" ] || git commit -qm "chore: fork release $tag.1"

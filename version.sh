#!/usr/bin/env bash
# Works out the version of the package in the folder `new/<name>`, from what changed in its API since the
# version $VERSION in the folder `old/<name>`: `version.sh <name> <what to write>`. Without $VERSION it's
# the first, 0.1.0. The folders have its name, as `som build` takes a package's own name from its folder.
#
# Both APIs are read by the same som, so that a som that writes them otherwise changes nothing.
set -euo pipefail

name=$1 out=$2
api="$PWD/api.txt"
changes="$PWD/changes.md"

# C code is compiled first, as `som api` needs its libraries. $SOM_TRUST is of `som-language/.github/setup`.
trust=${SOM_TRUST:-}
(cd "new/$name" && som build $trust .)
said=$(cd "new/$name" && som package . | sed -n 's/^name //p')
if [ "$said" != "$name" ]; then
  echo "::error::its @package.som calls it $said, not $name"
  exit 1
fi

if [ -z "$VERSION" ]; then
  version=0.1.0
  echo "The first version." > "$changes"
elif (cd "old/$name" && som build $trust . && som release bump . --file "$api" --at "$VERSION") > /dev/null; then
  version=$(cd "new/$name" && som release bump . --file "$api" --dry)
  (cd "new/$name" && som release changelog . --file "$api") > "$changes"
  if [ ! -s "$changes" ]; then echo "No changes to the API or to som code: to C code or scripts." > "$changes"; fi
  # The same API and the same som code: what changed is C, or a script.
  if [ "$version" = "$VERSION" ]; then version="${VERSION%.*}.$((${VERSION##*.} + 1))"; fi
else
  # som has changed and no longer reads the last version, so no program of today uses it.
  echo "::notice::$VERSION doesn't check with this som: taken for a breaking change"
  echo "som has changed: $VERSION doesn't check with it, and this does." > "$changes"
  IFS=. read -r major minor _ <<< "$VERSION"
  if [ "$major" = 0 ]; then version="0.$((minor + 1)).0"; else version="$((major + 1)).0.0"; fi
fi

echo "$name ${VERSION:-nothing} -> $version"
cat "$changes"
jq -n --arg version "$version" --rawfile changes "$changes" '{$version, $changes}' > "$out"

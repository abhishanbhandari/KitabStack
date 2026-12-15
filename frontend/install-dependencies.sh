#!/bin/sh
set -eu

dependency_stamp=node_modules/.kitab-dependency-manifest
manifest=$(sha256sum package.json package-lock.json)
installed_manifest=
if [ -r "$dependency_stamp" ]; then
    installed_manifest=$(cat "$dependency_stamp")
fi

if [ "$manifest" != "$installed_manifest" ] || [ ! -x node_modules/.bin/vite ]; then
    npm ci
    printf '%s\n' "$manifest" > "$dependency_stamp"
fi

exec "$@"

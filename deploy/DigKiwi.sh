#!/bin/sh
cd "$(dirname "$0")" || exit 1
unset NODE_OPTIONS NODE_PATH
exec node launcher.mjs

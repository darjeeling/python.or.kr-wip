#!/bin/sh
set -eu

# Kept as a compatibility shim for existing local tooling.  Production
# containers execute their web/worker/beat command directly.
exec "$@"

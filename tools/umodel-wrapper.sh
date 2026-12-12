#!/bin/bash
# umodel wrapper — UE Viewer built from source for Lineage 2 (.ukx/.usx/.utx) work.
# Build: see BUILD_NOTES.md in this directory.
export LD_LIBRARY_PATH=/home/archeage/AAemu/lineage/tools/ueviewer-build/sysroot/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
exec /home/archeage/AAemu/lineage/tools/ueviewer-build/src/umodel "$@"
#!/bin/sh
# Restore an exercise to its blank stub:   ./exercises/reset.sh ex02     (or: all)
cd "$(dirname "$0")" || exit 1
if [ -z "$1" ]; then
    echo "usage: ./exercises/reset.sh ex01|ex02|ex03|ex04|ex05|all"
    exit 2
fi
if [ "$1" = "all" ]; then
    cp .stubs/ex*.py . && echo "all stubs restored"
    exit 0
fi
f=$(ls .stubs/ | grep "^$1" | head -1)
if [ -n "$f" ]; then
    cp ".stubs/$f" . && echo "restored $f"
else
    echo "no stub matching '$1'"
    exit 1
fi

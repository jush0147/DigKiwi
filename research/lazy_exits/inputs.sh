#!/usr/bin/env bash
set -eu
mkdir -p target
xz -dc ../exit_choice/evidence/{input,v}.xz >target/all
test "$(wc -l <target/all)" -eq 763

#!/bin/bash
set -euo pipefail
source_file=Sources/XKit/Model/Entitlements/EntitlementTypes.swift
cp "$source_file" /tmp/xtool-fixed-entitlement-types.swift
trap 'cp /tmp/xtool-fixed-entitlement-types.swift "$source_file"' EXIT
swift --version
swift test --jobs 2 --filter CapabilityEntitlementTests > focused.log 2>&1 || { cat focused.log; exit 1; }
cat focused.log
cp base-entitlement-types.swift "$source_file"
set +e
swift test --jobs 2 --filter CapabilityEntitlementTests > base-regression.log 2>&1
base_status=$?
set -e
cat base-regression.log
test "$base_status" -ne 0
grep -q 'Test run with 3 tests in 1 suite failed.*9 issues' base-regression.log
cp /tmp/xtool-fixed-entitlement-types.swift "$source_file"
swift test --jobs 2 > suite.log 2>&1 || { cat suite.log; exit 1; }
cat suite.log

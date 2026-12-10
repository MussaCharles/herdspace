#!/usr/bin/env bash
# lib-release-report.sh holds report() of tests/run-release-check.sh. The script sources it from the
# root of the repository. It sets the variables status and ran.

# report NAME LOG STATUS prints the FAIL and RESULT lines of a log, and the exit code.
# A run that ends with a failure and no PASS line is a run that stopped early. Then it also
# prints the last STEP line of the log (the step that failed) and the end of the log, because the
# bare "pass=0 exit=1" of 0.34.0 said nothing. A log that is the artifact of the CI job keeps all.
report() {
  grep -E '^(FAIL|RESULT)' "$2" | grep -v '^RESULT pass=' | cut -c1-300
  if [ "$3" -ne 0 ] && ! grep -q '^PASS' "$2"; then
    echo "The run ended with exit=$3 and no PASS line. The step that failed: $(grep '^STEP ' "$2" | tail -n 1 | cut -c1-200)"
    echo "The end of ${2}:"
    tail -n 25 "$2" | cut -c1-300
  fi
  echo "RESULT $1 pass=$(grep -c '^PASS' "$2") exit=$3 log=$2"
  # shellcheck disable=SC2034 # tests/run-release-check.sh reads status.
  [ "$3" -eq 0 ] || status=1
  ran=$((ran + 1))
}

#!/usr/bin/env bash
# s13 dev: existing test suites + negative controls on the staged V2 code (dev copy of the workspace)
cd "$(dirname "$0")"
rm -f .suites_done
for spec in "testA scripts/tests/test_offline.py --out logs/data/testA_dev.json" \
            "testB scripts/tests/test_offline_b.py --out logs/data/testB_dev.json" \
            "negctl_b scripts/tests/negctl_b.py" \
            "campaign_sim scripts/s04_71_campaign.py simulate"; do


  set -- $spec; tag=$1; shift
  bash scripts/run_cpu.sh "dev_$tag" "$@" > "logs/data/suite_$tag.out" 2>&1
  echo "$tag exit=$?" >> .suites_done.tmp
done
mv .suites_done.tmp .suites_done

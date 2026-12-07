#!/bin/bash
# Download the S1 repos as tarballs (github.com is unreachable from this Mac;
# api.github.com and codeload.github.com are not) and record the exact commit.
# Usage: bash code/fetch_s1.sh   (writes repos/<name>/, repos/<name>.tar.gz, repos/MANIFEST.tsv)
set -u
cd "$(dirname "$0")/.."
mkdir -p repos papers
: > repos/MANIFEST.tsv
printf "repo\tstars\tdefault_branch\tsha\tdate\ttar_bytes\n" >> repos/MANIFEST.tsv
while read -r repo; do
  [ -z "$repo" ] && continue
  name="${repo//\//_}"
  [ -d "repos/$name" ] && { echo "skip $repo (already there)"; continue; }
  meta=$(curl -s -m 30 "https://api.github.com/repos/$repo")
  branch=$(printf '%s' "$meta" | python3 -I -c "import json,sys; d=json.load(sys.stdin); print(d.get('default_branch',''))")
  stars=$(printf '%s' "$meta" | python3 -I -c "import json,sys; d=json.load(sys.stdin); print(d.get('stargazers_count',''))")
  date=$(printf '%s' "$meta" | python3 -I -c "import json,sys; d=json.load(sys.stdin); print(d.get('pushed_at',''))")
  if [ -z "$branch" ]; then echo "MISS $repo (api error)"; continue; fi
  sha=$(curl -s -m 30 "https://api.github.com/repos/$repo/commits/$branch" | python3 -I -c "import json,sys; d=json.load(sys.stdin); print(d.get('sha','')[:12])")
  curl -sL -m 900 --retry 2 "https://codeload.github.com/$repo/tar.gz/$sha" -o "repos/$name.tar.gz"
  bytes=$(wc -c < "repos/$name.tar.gz" | tr -d ' ')
  mkdir -p "repos/$name" && tar xzf "repos/$name.tar.gz" -C "repos/$name" --strip-components=1 2>/dev/null \
    && printf "%s\t%s\t%s\t%s\t%s\t%s\n" "$repo" "$stars" "$branch" "$sha" "$date" "$bytes" >> repos/MANIFEST.tsv \
    && echo "OK $repo ($stars stars, $sha, ${bytes}b)"
  sleep 2
done < papers/s1_repos.txt

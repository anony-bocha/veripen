#!/usr/bin/env bash
# Restore pinned experiment images (they were wiped when the Docker data root was pruned).
set -u
for img in vulhub/struts2:2.3.34-showcase vulhub/struts2:2.3.30 vulhub/thinkphp:5.0.23 vulhub/elasticsearch:1.4.2; do
  echo "=== pulling $img"
  docker pull "$img" >/dev/null 2>&1 && echo "ok $img" || echo "FAILED $img"
done
echo "=== images present:"
docker images --format '{{.Repository}}:{{.Tag}}'

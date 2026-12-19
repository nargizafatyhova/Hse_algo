#!/bin/sh
set -eu
ensure_topic() {
  if ! docker compose exec -T redpanda rpk topic describe "$1" >/dev/null 2>&1; then
    docker compose exec -T redpanda rpk topic create "$1" -p "$2"
  fi
  docker compose exec -T redpanda rpk topic describe "$1" -s
}
ensure_topic moderation.requests 3
ensure_topic moderation.requests.dlq 1

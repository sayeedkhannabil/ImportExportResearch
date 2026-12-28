#!/bin/bash
# PreToolUse guard for source archives, saved research, credentials and applied migrations.
# Edit/Write calls on protected files are denied. Destructive shell commands ask first.
# This matches command text, so it catches accidents. It is not a security boundary.
set -uo pipefail

root="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"

decide() {
  jq -n --arg d "$1" --arg r "$2" \
    '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: $d, permissionDecisionReason: $r}}'
  exit 0
}

payload=$(cat)
if ! tool=$(jq -er '.tool_name' <<<"$payload"); then
  echo "protect-data.sh could not read the tool call, so it was blocked." >&2
  exit 2
fi

case "$tool" in
Edit | Write)
  path=$(jq -r '.tool_input.file_path // ""' <<<"$payload")
  [[ "$path" == "$root"/* ]] || exit 0
  rel="${path#"$root"/}"
  case "$rel" in
  .env | */.env)
    decide deny ".env holds local credentials. Ask the user to edit it, or change .env.example." ;;
  data/raw/*)
    decide deny "data/raw holds original downloads that must stay unchanged. Use the refresh pipeline to add releases." ;;
  database/migrations/versions/*)
    if git -C "$root" cat-file -e "HEAD:$rel" 2>/dev/null; then
      decide deny "This migration is already committed and may be applied. Add a new revision instead."
    fi ;;
  esac
  ;;
Bash)
  # Join continued lines so each command can be matched on one line.
  command=$(jq -r '.tool_input.command // "" | gsub("\\\\\n"; " ")' <<<"$payload")
  has() { grep -Eq -- "$1" <<<"$command"; }
  s='[[:space:]]'
  start="(^|[^[:alnum:]_.-])"
  args='[^;&|]*'
  data="($s|[\"'/=])data([/\"'*[:space:];&|)]|\$)"

  if has "${start}docker(-compose|$s)${args}${s}down$s${args}(-[a-zA-Z]*v|--volumes)" ||
    has "${start}docker(-compose|$s)${args}${s}rm$s(${args}$s)?-[a-zA-Z]*v" ||
    has "${start}docker$s+volume$s+(rm|remove|prune)" ||
    has "${start}docker$s+system$s+prune${args}--volumes"; then
    decide ask "This can delete the pgdata volume, which holds saved research. Check for a current backup first."
  fi
  if has "${start}alembic$s(${args}$s)?downgrade"; then
    decide ask "Downgrading drops research tables and their contents. Check for a current backup first."
  fi
  if has "${start}(rm|rmdir|unlink|mv|truncate|shred)($s${args})?${data}" ||
    has "${start}rm$s${args}research\.sqlite" ||
    has "${start}find($s${args})?${data}${args}-delete" ||
    has "${start}find($s${args})?${data}${args}-exec$s+rm"; then
    decide ask "This removes or moves files under data/, which git does not track and cannot restore."
  fi
  if has "${start}git$s(${args}$s)?clean$s(${args}$s)?-[a-zA-Z]*[xX]"; then
    decide ask "git clean with -x or -X deletes ignored files, including data/ and .env."
  fi
  ;;
esac
exit 0

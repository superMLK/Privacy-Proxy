#!/bin/sh
# 檢查 Git 追蹤的檔案沒有禁止公開的路徑。不只依賴 .gitignore，因為 git add -f 可以繞過它。
set -eu
cd "$(git rev-parse --show-toplevel)"
bad=$(git -c core.quotePath=false ls-files | grep -E \
  '^(private|openspec|\.supermilk|\.claude|\.agents)/|計劃書|(^|/)(Local\.xcconfig|\.DS_Store|\.env[^/]*|AGENTS\.md|CLAUDE\.md|skills-lock\.json)$|\.(pem|p12|key|mobileprovision)$' || true)
if [ -n "$bad" ]; then
  echo "下列檔案不可公開，請以 git rm --cached 移除：" >&2
  echo "$bad" >&2
  exit 1
fi
if git grep --cached -n "DEVELOPMENT_TEAM = " -- '*.pbxproj'; then
  echo "Apple 團隊代號請放在 ios/Local.xcconfig" >&2; exit 1
fi
echo "公開邊界檢查通過"

.PHONY: setup save-planning

setup: ## clone 之後執行一次，啟用 commit 前檢查
	git config core.hooksPath .githooks

# 計劃書、openspec/ 與 private/ 不公開，改由專案外的另一個 Git 保存版本。沒有遠端，不會上傳。
PLANNING = git --git-dir="$(CURDIR)/../Privacy-Proxy-planning.git" --work-tree="$(CURDIR)"
save-planning:
	@test -d ../Privacy-Proxy-planning.git || { git init -q --bare ../Privacy-Proxy-planning.git && \
	  git --git-dir=../Privacy-Proxy-planning.git config core.bare false; }
	@$(PLANNING) add -A -f -- 'Privacy-Proxy 可行性評估與實作計劃書' openspec private ':(exclude)private/redteam-home'
	@$(PLANNING) diff --cached --quiet && echo "沒有變更" || \
	  $(PLANNING) -c user.name="$$(git config user.name)" -c user.email="$$(git config user.email)" \
	    commit -q -m "保存規劃文件 $$(date '+%F %T')"

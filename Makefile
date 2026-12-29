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

.PHONY: test-api test-kms
# 對執行中的 A 與 B 執行同一組測試。管理員帳號取自初始化容器產生的測試資料。
test-api:
	@admin=$$(docker run --rm --network none -v privacy-proxy_seed:/seed:ro --entrypoint python3 privacy-proxy-local/init -c \
	  'import json; a = json.load(open("/seed/seed.json"))["admin"]; print(a["username"], a["password"])') && \
	for port in 8081 8082; do echo "== $$port"; \
	  MERCHANT_URL=http://127.0.0.1:$$port ADMIN_USER=$${admin% *} ADMIN_PASSWORD=$${admin#* } python3 tests/merchant_api.py || exit 1; \
	done

# 在商戶映像內，對初始化容器建立的真實 token 測試 KMS
test-kms:
	docker build -q --target kms-test -t privacy-proxy-local/kms-test merchant
	docker run --rm --network none --read-only --tmpfs /tmp --cap-drop ALL \
	  -v privacy-proxy_b-app:/run/merchant:ro -v privacy-proxy_b-kms:/run/kms:ro privacy-proxy-local/kms-test

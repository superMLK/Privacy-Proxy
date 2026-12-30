.PHONY: setup save-planning

setup: ## clone 之後執行一次，啟用 commit 前檢查
	git config core.hooksPath .githooks

# 計劃書、.supermilk/ 與 private/ 不公開，改由專案外的另一個 Git 保存版本。沒有遠端，不會上傳。
PLANNING = git --git-dir="$(CURDIR)/../Privacy-Proxy-planning.git" --work-tree="$(CURDIR)"
save-planning:
	@test -d ../Privacy-Proxy-planning.git || { git init -q --bare ../Privacy-Proxy-planning.git && \
	  git --git-dir=../Privacy-Proxy-planning.git config core.bare false; }
	@$(PLANNING) add -A -f -- 'Privacy-Proxy 可行性評估與實作計劃書' .supermilk private ':(exclude)private/redteam-home'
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

GITLEAKS_IMAGE = ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
SEMGREP_IMAGE = semgrep/semgrep:1.190.0@sha256:7addb2e70ff1a67e571b3b5ace219c6148b3cb0ba533008a6e1cf5d6ef164402
TRIVY_IMAGE = aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36

.PHONY: t12 check scan-secrets scan-code scan-config scan-images scan-merchant
t12:
	python3 tests/t12.py

check: ## 不需要啟動服務的檢查
	tests/repo-boundary.sh
	python3 tests/check_pins.py
	python3 -m unittest arena/test_*.py tests/test_*.py

scan-secrets:
	docker run --rm --network none -v "$(CURDIR):/repo:ro" $(GITLEAKS_IMAGE) git --redact --no-banner /repo

SEMGREP = docker run --rm -v "$(CURDIR):/src:ro" -w /src $(SEMGREP_IMAGE) semgrep scan --metrics=off --disable-version-check
scan-code:
	$(SEMGREP) --error --severity ERROR --severity WARNING \
	  --config p/python --config p/dockerfile --config p/github-actions --config p/swift .

TRIVY = docker run --rm -v privacy-proxy-trivy:/root/.cache/trivy -v "$(CURDIR)/build:/work" $(TRIVY_IMAGE)
scan-config:
	docker run --rm -v "$(CURDIR):/repo:ro" $(TRIVY_IMAGE) config --quiet --severity HIGH,CRITICAL --exit-code 1 \
	  --skip-dirs merchant,private,.supermilk,.claude,.agents /repo

# 每個自建映像都產生 SBOM。商戶映像只報告弱點，其他映像有 High 以上就失敗。
IMAGES = init merchant
scan-images:
	mkdir -p build/sbom
	for i in $(IMAGES); do docker save -o build/$$i.tar privacy-proxy-local/$$i && \
	  $(TRIVY) image --quiet --input /work/$$i.tar --format cyclonedx --output /work/sbom/$$i.cdx.json || exit 1; done
	for i in $(IMAGES); do code=1; [ $$i = merchant ] && code=0; echo "== $$i"; \
	  $(TRIVY) image --quiet --input /work/$$i.tar --scanners vuln --severity HIGH,CRITICAL --exit-code $$code || exit 1; done
	rm -f build/*.tar

scan-merchant: ## 結果寫進不公開的 private/
	mkdir -p private/scan
	docker run --rm -v "$(CURDIR)/merchant:/src:ro" -v "$(CURDIR)/private/scan:/out" -w /src $(SEMGREP_IMAGE) \
	  semgrep scan --metrics=off --disable-version-check --quiet --config p/java --config p/security-audit --config p/owasp-top-ten --json --output /out/merchant.json .
	docker run --rm -v "$(CURDIR)/merchant:/src:ro" -v "$(CURDIR)/private/scan:/out" $(TRIVY_IMAGE) \
	  config --quiet --severity HIGH,CRITICAL --format json --output /out/merchant-config.json /src
	@python3 -c 'import json; r = json.load(open("private/scan/merchant.json"))["results"]; print(f"{len(r)} 項結果已寫入 private/scan/merchant.json")'

.PHONY: build-ios test-ios
IOS_DESTINATION = platform=iOS Simulator,name=iPhone 17,OS=26.0
XCODEBUILD = xcodebuild -project ios/PrivacyProxy.xcodeproj -scheme PrivacyProxy -derivedDataPath build/ios CODE_SIGNING_ALLOWED=NO
build-ios:
	$(XCODEBUILD) -destination 'generic/platform=iOS Simulator' build

test-ios:
	$(XCODEBUILD) -destination '$(IOS_DESTINATION)' -collect-test-diagnostics never test

# 臺中市空氣品質自動化資料蒐集系統

從[環境部 aiR 空氣網](https://wot.moenv.gov.tw/)網站實際使用的公開 API，蒐集臺中市政府微型感測器、校園感測器及國家測站資料。以 Python 3.12+ 執行，預設每小時蒐集，保存原始回應、去重歷史、最新 CSV、樣本平均及資料品質報告。

## 已完成的真實驗證

驗證日期：2026-11-28 至 2026-11-29，Asia/Taipei。

| 項目 | 結果 |
|---|---:|
| 臺中市測站位置 | 2,003 |
| 政府微型感測器 | 1,387 |
| 校園感測器 | 608 |
| 國家測站 | 8 |
| 有測站位置的行政區 | 29 / 29 |
| 已保存真實觀測 | 43,005 筆 |
| 曾成功取得觀測的測站 | 1,180 |
| 固定時段重跑新增 | 0 筆 |
| 固定時段排除重複 | 27,954 筆 |
| 較早時段回補新增 | 13,891 筆 |

這是交付時的快照，執行後以 `data/quality/latest.json`、`data/station_distribution.csv` 為準。**清單有位置不代表測站仍在線，也不代表該站有公開觀測。**校園端點在實測時段皆回覆 `no_data`；國家測站較早時段取得 6 站資料，最近時段曾是空資料，重查後又取得延遲到達的 6 筆 22:00 觀測。民間圖層的網站前端限定登入使用，本程式不請求該受限圖層。

已交付資料為 2026-11-26 02:00–02:55，以及 2026-11-28 22:00 至 2026-11-29 00:00 的實際 API 時槽，**中間期間尚未完整回補**。正式排程會在可取得期間內依預算修補，或手動執行 `--backfill-hours 72`。

## 快速開始

在本專案目錄執行，而非上層目錄：

```powershell
cd "D:\User\Desktop\空氣汙染資料\taichung_air_collector"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m pytest -q
```

Linux / macOS：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
.venv/bin/python -m pytest -q
```

每次執行自動刷新測站清單、比對臺中市界線、取得觀測、去重、保存歷史與報告。結束碼 `0` 表示蒐集流程完成；`1` 表示網路、格式、參數或其他錯誤，可能已有部分成功資料。正常的 `no_data` 會記入報告，不假裝成網路失敗。

目前不需要 API Key。不要把個人憑證或 Token 放進程式、設定檔或版本庫。

本次工作環境使用上層 `.tools` 安裝依賴；交付專案不依賴該目錄，請依上述方式安裝即可。

## 資料來源與限制

詳細證據、HTTP 方法、參數、回應、編碼與歷史驗證見 [API 分析](docs/API_ANALYSIS.md)。

- 實際呼叫的是網站公開的 `https://wot.moenv.gov.tw/Layer/` 同源端點。其 `url` 參數中有網站自己的內部服務位址，僅作為原樣傳給公開代理的參數，不直接連線私人 IP。
- 公開清單回傳完整 JSON 陣列，觀測回傳單一小時的壓縮字典；沒有 cursor、offset 或 page。程式依來源及小時遍歷，不虛構分頁規則。若回應格式改變會報錯。
- 政府微型感測器分類為 `government_micro`，校園為 `school`，國家測站為 `national`。未把微型感測器全標成民間站。
- 環境部是轉供窗口。校園 `projectType=sinica_lass` 按網站說明標記中研院／教育部／LASS；無法確認個別維護單位者保留說明，不推測。
- 公開整批端點僅提供 PM2.5，`aqi`、`pm10`、`o3` 留空。沒有另算 AQI，也沒有從 sample 複製污染物數值。
- 公開端點沒有原始儀器秒級觀測時間。`timestamp` 保存網站對應的五分鐘時槽標籤（國家測站通常只有整點資料），**不能宣稱是儀器原始採樣時刻**。`collected_at` 是收到該回應後的本機時間，均為 `+08:00`。
- 原始 PM2.5 已以 μg/m³ 表示；政府及國家圖層為十六進位整數，校園為十進位數字。保留 API 的精度，沒有美化或截斷大於 300 的原值。
- 五分鐘時槽不構成上游每五分鐘更新的保證。網站前端以五分鐘時間軸更新微型圖層，國家圖層每小時更新；來源可能延遲或停擺。
- 空氣網提醒微型感測器易受環境干擾、僅代表小範圍變化；研究時應保留來源、品質旗標及時間，不能把不同儀器當成同精度資料。

## Sample 與 CSV 定義

原始 `sample_taichung_citizen_stations.csv` 已逐位元組複製保存：UTF-8 BOM、18 筆、12 欄，全部 `tier=citizen`，`scale_level=1` 有 14 筆、`2` 有 4 筆。Sample 沒有觀測時間、來源驗證或單位定義，只作格式參考，**未匯入正式資料**。

輸出使用 UTF-8（不加 BOM），保留 sample 12 欄順序，再附加兩個時間欄：

```text
station_id,name,tier,scale_level,agency,district,lon,lat,aqi,pm25,pm10,o3,timestamp,collected_at
```

| 欄位 | 型態與定義 |
|---|---|
| station_id | 字串，`wot:{source_type}:{source_id}`，跨來源不衝突 |
| name | 原始名稱；校園優先使用 `desc` |
| tier | 實際來源分類，見上節 |
| scale_level | API 無 sample 的分級定義，因此留空 |
| agency | 可確認的提供單位或轉供窗口 |
| district | 官方區界多邊形比對，含邊界點；恰在共同邊界時按區名排序固定選一個 |
| lon, lat | WGS84 十進位經緯度 |
| aqi, pm25, pm10, o3 | 數字或空欄；PM2.5 單位 μg/m³，其餘目前未提供、留空 |
| timestamp | ISO 8601 `+08:00`，API 時槽時間 |
| collected_at | ISO 8601 `+08:00`，本次取得資料的時間 |

0 是有效數字，不代表缺值。空時槽不建立虛構觀測；有來源旗標但缺少數值的紀錄則保留空欄並記錄原因。負值、極高值保留原始紀錄並標記，負值不列為有效 PM2.5 或納入樣本平均。

臺中篩選使用[國土測繪中心鄉鎮市區界線](https://data.gov.tw/dataset/7441)，1140318 版，全臺主圖層擷取臺中 29 區，由 TWD97 經緯度轉為 WGS84。來源、授權及下載 SHA256 記於 `data/boundaries/source.json`。不以臺中外接矩形或名稱猜測行政區；明確落在市界外的資料不收入臺中 CSV。

## 專案結構

```text
taichung_air_collector/
├── README.md / requirements.txt / config.yaml / main.py
├── sample_taichung_citizen_stations.csv
├── src/                  # API、站點、清理、儲存、品質、共用工具
├── tests/                # 明確標記的合成測試資料，僅寫入暫存目錄
├── tools/                # 可重現網站分析與驗證工具
├── examples/load_data.html
├── docs/                 # API 分析、測試紀錄、真實回應證據
├── data/
│   ├── boundaries/       # 29 區官方 GeoJSON 與來源
│   ├── raw/              # 原始 JSON gzip + HTTP 來源／SHA256
│   ├── processed/        # 歷史 CSV，按年月保存，過大時改為小時分片
│   ├── hourly/           # 每日一檔的觀測樣本平均與有效樣本數
│   ├── flags/            # 永久保存觀測異常原因（有異常時建立）
│   ├── quality/          # 每次品質報告與 latest.json
│   ├── stations.csv      # 所有曾發現的臺中測站基本資訊
│   ├── station_distribution.csv
│   ├── latest.csv        # 每站最後保存的實際觀測；可能過期
│   ├── revisions.csv     # 缺值補齊或來源改值稽核（需要時建立）
│   └── state.json        # 回補嘗試時間與檢查點
├── logs/                 # 輪替執行記錄
└── .github/workflows/collect.yml
```

`stations.csv` 除前 8 個站點欄位，另有 `source_type,source_id,project_type,description,source_url`；它是站點目錄，不是觀測表。歷史、`latest.csv` 才使用完整 14 欄格式。`stations.csv` 保留曾發現但現已不在清單的測站，報告的「本次發現」只計此次清單。

### 歷史、去重與來源改值

唯一鍵為 `station_id + timestamp`。重跑保留原來 `collected_at`，不因再次收到相同值而改寫。新鍵加入歷史，既有非空數值不覆寫；若同鍵原先缺值、後來收到有效值，僅補空欄並在 `revisions.csv` 保存前後完整內容。衝突的非空值保留第一個版本並記錄 incoming。這些均不算「新增觀測鍵」。

CSV 使用同目錄暫存檔、flush、fsync、原子替換，單機以 OS lock 防止同時寫入。檢查點最後寫入，意外中止可重播而不重複。多個 CSV 檔不是資料庫交易；中斷時已完成檔案保留，下次執行補齊衍生檔。

初期檔名為 `data/processed/taichung_air_YYYY-MM.csv`。單月超過 **40 MiB** 時，自動完整遷移至 `data/processed/YYYY-MM/taichung_air_YYYY-MM-DDTHH.csv`，確認分片均寫出後才移除原月檔；中斷後可續作。這是為避免單月五分鐘資料超過 GitHub 單檔限制。程式同時支援兩種形式，讀全部資料請用 `Storage.paths()` 或遞迴 glob。不要把舊月檔另放回同一 processed 目錄。

### 小時最新值與平均

每小時排程會下載該小時已可取得的多個時槽，也會重查前幾小時，**不是每小時只保留一筆最新值**。`latest.csv` 每站只留最後一筆，並不等於小時平均。

`data/hourly/pm25_hourly_YYYY-MM-DD.csv` 另存 `station_id,hour,pm25_mean,valid_samples,unit,method`。使用已保存、去重、非負且有限的 PM2.5 時槽計算算術平均，記錄實際有效數。只有一筆就標 `valid_samples=1`；不插值、不補 0、不以重複回應增加樣本數。這是**可取得 API 時槽的樣本平均**，缺樣本時不應當作完整一小時平均，且國家測站上游值是否已平均仍依原提供者定義。來源旗標尚無公開碼表，本版僅按數值有效性計算；嚴格研究請再結合 `flags/` 篩選。

## 歷史回補與自動修補

```powershell
# 在 API 可取得的最近 72 個小時時槽內完整要求回補
.\.venv\Scripts\python.exe main.py --backfill-hours 72

# 指定時間，含首尾；可含分鐘，會依觀測時槽精確篩選
.\.venv\Scripts\python.exe main.py --start "2026-11-29T08:15:00+08:00" --end "2026-11-29T09:30:00+08:00"

# 本機持續執行；電腦必須開機，雲端部署請用下節 Actions
.\.venv\Scripts\python.exe main.py --daemon
```

範例日期請改為執行當下仍在保留期間內的日期。無時區時間視為 Asia/Taipei；`Z` 或其他 offset 轉為臺灣時間。過期、未來、start 大於 end 等參數會失敗，不生成歷史值。

設定檔預設首次取最近 3 個小時時槽，之後每次檢查最近 72 個小時的已保存資料，以五分鐘（國家站為一小時）預期時槽辨識缺口：

1. 優先刷新最近 3 小時，取得延遲回傳資料。
2. 較舊缺口按最久未嘗試優先，未嘗試時優先即將到期的時段，避免校園長期無資料佔滿工作。
3. 已嘗試但缺資料的舊時段預設隔 6 小時才再試，每次最多 30 個來源／小時區塊。
4. 指定起訖或 `--backfill-hours` 不受 30 區塊限制，最多 72 小時 × 3 個來源；仍逐次限速、重試。
5. `no_data`、空字典、離線站皆不等於 0。來源永久缺資料、API 過期、長期排程中斷或請求預算不足的缺口不能保證補齊，保留為缺口。

網站時間軸明示最近 72 小時，實測成功取得約 70–71 小時前政府及國家資料；這不是官方保留期 SLA。每小時區塊依本地整點計算，最早允許到「目前整點減 71 小時」，保守避免超出網站時間窗。校園歷史功能前端存在，但本次沒有取得校園觀測，不宣稱已成功回補。

## 設定與異常處理

`config.yaml` 可調本機間隔、timeout、重試、請求間隔、回補窗口及保留策略。預設單線程，每次請求間隔至少 1 秒，逾時 45 秒、最多 4 次，429、408、5xx、斷線及 Timeout 使用指數退避與 jitter。遵守秒數或 HTTP-date 格式 `Retry-After`；等待超過本次預算就停止該請求，交由下次排程，不提前重試。403、404 等不重試，不嘗試繞過登入。

TLS 預設完整驗證。企業代理有自訂 CA 時，可用 `AIR_CA_BUNDLE` 指定可信任的 PEM；本次 Python 3.13 遇到代理 CA 缺少 Subject Key Identifier，以 `AIR_TLS_LEGACY_CA=1` 移除額外 strict 檢查後完成連線，**仍驗證憑證鏈及主機名**。一般環境不用設定，程式從未使用 `verify=False`。

```powershell
# 僅在同類已確認 CA 相容性問題時使用
$env:AIR_TLS_LEGACY_CA = '1'
.\.venv\Scripts\python.exe main.py
```

原始回應以 gzip 保存，附 request URL、method、response headers、取得時間、SHA256；預設保留 7 天且上限 200 MiB。Log 每檔 2 MB、保留 3 個輪替檔。每次品質報告預設保留 30 天，`latest.json` 保留。觀測異常原因及修訂稽核獨立永久保存，不因 raw 清理而失去理由。若研究需長期重做原始解碼，應在到期前將 raw 同步至外部儲存；摘要雜湊不能取代原始內容。

## 資料品質報告

每次 `data/quality/latest.json` 包含發現總數、類型及 29 區分布、成功取得觀測站數、PM2.5 有效／缺失／異常數、其餘污染物空值數、重複數、過期數、新增數、修訂數、最早／最新時間、失敗嘗試次數、來源狀態、剩餘缺口及異常原因。

「本次」數量是本次解碼、寫入去重前的紀錄數；新增及重複依唯一鍵計數。PM2.5 有效表示有限非負數字，不代表已經過儀器校正。過期門檻預設 3 小時，回補舊資料被列為過期是預期行為；另提供 `stale_latest_stations`，用於判斷最新站況。沒有任何觀測的站另外列於 `stations_without_observations`，不虛構空觀測列。`missing_station_slots_in_repair_window` 按來源時槽假定計算完整性，不表示上游保證每個站都應回傳。

## GitHub Actions 雲端部署

**目前已備妥 workflow 並通過 actionlint，尚未連上 Repository，也未在 GitHub runner 實跑。**上層工作目錄沒有 Git Repository，沒有提供遠端網址；以下是部署步驟。

1. 在 GitHub 建立空 Repository。使用標準 Ubuntu runner 的公開 Repository 可免 runner 費用；若資料不適合公開，使用私有庫並自行核對帳戶額度。
2. 將**本專案內容放在 Repository 根目錄**，讓 `.github/workflows/collect.yml` 位於根目錄下。不要把上層 `.tools` 放進去。
3. 在本專案目錄執行下列命令，將 `<YOUR_REPOSITORY_URL>` 替換成自己的網址：

```bash
git init -b main
git add .
git commit -m "Initialize Taichung air collector"
git remote add origin <YOUR_REPOSITORY_URL>
git push -u origin main
```

4. 在 Repository 的 Settings → Actions → General 確認 Actions 及 workflow 寫入權限可用。workflow 已宣告 `contents: write`。若組織政策或受保護分支禁止 bot push，須調整相應權限或改成資料分支 PR 流程，不能靠 Token 繞過政策。
5. 到 Actions → Collect Taichung air data → Run workflow，手動執行。可輸入 `backfill_hours=72`，不需要輸入 secrets。
6. 檢查執行成功、資料 commit、`data/quality/latest.json`，並下載該次 raw/log artifact 確認。確認 Actions 的排程已啟用。

預設 cron `17 * * * *`，即 UTC 每小時第 17 分；臺灣也是每小時第 17 分。避開整點擁塞。**改 `config.yaml.interval_minutes` 只影響本機 daemon，不會修改 GitHub cron；雲端頻率須同時修改 workflow。**

workflow 安裝 Python、執行單元測試、蒐集後 commit/push；先檢查 CSV 是否有變，沒有 CSV 變更就不 commit，即使報告執行時間或 checkpoint 有變也不單獨 commit。成功的部分資料可在該次 API 部分失敗時保存，但 workflow 最終仍顯示失敗。`concurrency` 保證此 workflow 不同時寫入；使用一般 push，遇外部使用者同時 push 時會失敗，不 force push，下次排程再收集。不要同時由別的 workflow 直接寫相同資料。

raw、完整輪替 Log 及每次報告不加入 Git；每次以 artifact 保留 7 天。Git 僅保存 CSV、必要 checkpoint 與最新報告。Secrets 目前不需要；日後若改用需 Key 的官方來源，請以 Repository Secrets 注入環境變數並修改來源 adapter，不要把 key 寫進設定或 URL 範例。

### 排程與容量限制

- [GitHub 排程規則](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)：只在預設分支執行；尖峰可能延遲甚至丟棄排程；公開庫 60 天沒有活動可能停用，fork 需自行啟用。這不是保證每小時準點的服務，停機超過 API 保留期無法救回資料。
- [Actions 費用](https://docs.github.com/en/billing/concepts/product-billing/github-actions)：公開庫標準 runner 免費，私有庫運算及 artifact/cache 有方案額度與計費條件。artifact 七天保留可減少累積，但不是無限免費空間。
- [GitHub 大檔限制](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)：超過 50 MiB 警告，超過 100 MiB 阻擋，建議 Repository 小於 1 GB、強烈建議小於 5 GB。因此本程式在月檔 40 MiB 即自動分片，平均值改按日保存。
- 以本次 1,387 個政府站、每站每日最多 288 筆、實際 CSV 約 185 bytes/筆估算，完整五分鐘資料約 7,390 萬 bytes／日、約 2.2 GB／30 日，尚未含 Git 歷史、校園、原始回應。這只是容量估計，非聲稱每站都有資料。刪除工作樹舊檔不會消除 Git 歷史。
- 即使分片符合單檔限制，長期逐小時 commit 全量歷史仍會讓 Git 增長。**此 CSV 回存模式適合起步，長期正式運作應把歷史外移。**可將日期分割 Parquet／gzip CSV 存入 S3 相容物件儲存，或採託管 PostgreSQL／時序資料庫；Git 只留程式、站點目錄、`latest.csv` 及品質摘要。免費層容量與政策依服務另查，不能保證永久免費。導出驗證與備份完成後再規劃封存，程式不會自動刪除歷史觀測。

## D3.js 使用

`data/latest.csv` 是標準 CSV；範例用空字串轉 `null`，避免 JavaScript `Number('')` 把缺值轉成 0。

```powershell
.\.venv\Scripts\python.exe -m http.server 8000
```

瀏覽 `http://localhost:8000/examples/load_data.html`。範例需網路載入 D3.js；伺服器根目錄為專案目錄。範例顯示前 20 站，實際讀取全部 `latest.csv`。

## 測試與重現分析

```bash
python -m pytest -q
python -m src.inspect_api
# 需要瀏覽器分析或重建官方圖資時才裝額外依賴
python -m pip install -r requirements-inspect.txt
python tools/browser_inspect.py
python tools/get_boundary.py
python tools/test_d3.py
```

瀏覽器工具使用已安裝的 Chrome；伺服器排程完全不需要 Playwright。`tools/discover.py`、`probe.py` 保存原始網站分析證據；`get_boundary.py` 重新下載官方界線。工具中的 Python 3.13 CA 相容模式仍保留 TLS 驗證。`tools/check_workflow.py` 從官方 actionlint release 下載、驗證 checksum 再執行，僅供本機 Windows 驗證。

完整結果見 [測試紀錄](docs/TEST_RESULTS.md)、`docs/live_validation.json`、`docs/d3_validation.json`、`docs/workflow_validation.json`。單元測試使用明確標示的合成資料，絕不寫入正式 data。

## 尚未解決及研究使用前須確認

校園公開端點持續 `no_data`、民間圖層存取受限、最近國家站空回應、單站儀器原始時間與上游平均定義未提供、品質旗標沒有公開碼表、一般公開端點非穩定版本化資料服務、以及 GitHub hosted runner 尚未實跑。這些限制已記錄，不以 sample、插值或替代來源假裝完成。本版沒有切換到其他平台資料；若日後改接其他官方 API，應新增來源命名空間並記錄儀器及時間定義差異。

資料出處：環境部 aiR 空氣網；行政區界線：內政部國土測繪中心。[空氣網連結之網站資料開放宣告](https://www.moenv.gov.tw/announcement/publicdeclare/913.html)及第三方資料來源條件應一併保留，不以本專案授權取代原資料授權。

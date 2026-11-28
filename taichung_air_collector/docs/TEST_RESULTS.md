# 執行與測試結果

測試於 2026-11-28–29、Windows、Python 3.13.3 執行。正式預期平台為 Python 3.12+；GitHub Ubuntu runner 尚未實跑。所有數字均來自本機實際輸出，不把靜態檢查等同部署成功。

## 真實 API 與資料

首次 `python main.py`：HTTP 請求 12 次、失敗嘗試 0 次，發現臺中 2,003 站，取得其中 1,172 站的 29,108 筆 PM2.5 觀測。

第二次固定區間：

```text
python main.py --start 2026-11-28T22:00:00+08:00 --end 2026-11-28T23:55:00+08:00
stations=2003 added=0 duplicates=27954 pm25_valid=27954
```

第三次較早歷史回補：

```text
python main.py --start 2026-11-26T02:00:00+08:00 --end 2026-11-26T02:55:00+08:00
stations=2003 added=13891 duplicates=0 pm25_valid=13891
```

其中政府 13,885 筆、國家站 6 筆。回補前先建立全部原始鍵及每列 SHA256 baseline，回補後逐一核對：29,108 筆舊資料每列內容保持不變，總數增加為 42,999，唯一鍵重複 0。所有 CSV 觀測的座標重新比對官方臺中區界、時間重新解析 offset、14 欄順序與污染物空欄逐筆驗證。結果見 [live_validation.json](live_validation.json)。完整紀錄也保存在 logs 與各次品質報告。

後續重查 2026-11-28 22:00，國家測站由原本空 data 變成 6 筆延遲觀測，正常追加後總數為 **43,005**，原本資料仍保留。此結果推翻了驗證工具對「已結束約兩小時的區間必定不再新增」的假設，工具該次 SHA256 不變斷言失敗，並非蒐集器覆寫歷史。已改用較早保存的 2026-11-26 02:00 區間完成最後重跑；具體結果及歷史檔 SHA256 見 [idempotence_validation.json](idempotence_validation.json)，延遲資料證據見 [late_arrival_validation.json](late_arrival_validation.json)。

## 使用者要求的 12 項驗證

| 項目 | 狀態與證據 |
|---|---|
| 1. API 連線 | 成功，HTML／JS／XHR／直接 HTTP，原始回應與 SHA256 保存 |
| 2. 真實站點 | 成功，全臺清單經臺中篩選為 2,003 站 |
| 3. 臺中篩選 | 成功，29 區完整官方多邊形；所有輸出觀測逐筆重新核對 |
| 4. 經緯度 | 成功，來源經緯度及區界轉 WGS84；每筆皆有合法市內座標 |
| 5. PM2.5 | 成功，正式保存 43,005 筆；政府十六進位解碼，國家站較早時段成功 |
| 6. sample 欄位 | 成功，前 12 欄順序完全保留，再附 timestamp、collected_at；原 sample 保留 |
| 7. UTC+8 | 成功，所有正式列 timestamp／collected_at 解析後 offset 皆 28,800 秒，另有 UTC 跨日單元測試 |
| 8. 重跑去重 | 成功，固定歷史區間新增 0，排除 27,954 重複；正式資料全部 key 唯一 |
| 9. 缺值 | 成功，公開 API 未提供 aqi、pm10、o3 均保留空欄；0／空值／異常數值另有合成單元測試 |
| 10. 歷史追加 | 成功，較早真實區間增加 13,891，舊列內容全部不變；跨月與分片另有單元測試 |
| 11. Actions | actionlint v1.7.12 exit 0，YAML trigger／權限／concurrency 單元測試通過；未在 GitHub 執行 |
| 12. D3.js | Chrome 實際執行 d3.csv，載入 1,180 站、ID 唯一、PM2.5 數字、缺失臭氧 null、時間可解析 |

## 單元測試

測試資料均明確使用 `SYNTHETIC_TEST_STATION`、`TEST ONLY` 或 `test:` ID，僅寫 pytest 暫存路徑，不混入正式 data。

涵蓋：429 Retry-After、500/503 重試耗盡、Timeout、403 不重試、過長 Retry-After 不提前重試、schema 改變報錯、raw metadata、十六進位與十進位、五分鐘時間、空時槽／空數值／真實 0、異常旗標／負值／高值、臺北市外點排除、跨來源 ID 隔離、UTC 跨日、小時樣本數、去重、原子保存、跨月追加、缺值補齊與來源改值稽核、40MiB 門檻分片邏輯（以小門檻測試）、OS lock、歷史窗口、缺口重試間隔及 Actions 結構。

最後執行結果另寫 `unit_test_results.txt`。最初完整執行為 `25 passed`；最終新增整個流程的指定分鐘篩選、去重及缺口公平排程回歸測試後，為 27 passed。

## 瀏覽器與 workflow 驗證

[d3_validation.json](d3_validation.json)：`error=null,rows=1180`，所有有效時間／唯一 ID／數字 PM2.5／臭氧 null 檢查皆為 true。已人工查看 [D3 載入截圖](evidence/d3_preview.png)，頁面能顯示繁體中文站點與觀測時間。favicon 404 只代表範例沒有網站圖示，不影響 CSV 載入。

[workflow_validation.json](workflow_validation.json)：下載官方 actionlint、核對 release checksum，v1.7.12 執行 exit code 0、stdout／stderr 為空。未啟用外部 ShellCheck/Pyflakes；這不是雲端部署證明。尚無遠端 Repository 或 GitHub runner 結果。

## 明確未成功或未測事項

- 校園 metadata 成功，但目前與歷史觀測 `no_data`；成功資料分支只做前端解碼分析與合成測試。
- 民間圖層受前端登入限制，未請求，不宣稱有取得民間資料。
- 國家站最近時段是空資料，只有較早時段取得觀測；不能把 8 個位置都當成即時有效。
- 交付包含幾個真實時段，沒有執行完整連續 72 小時回補；程式提供該功能，排程逐次修補。
- 未驗證單站 chart API 可用性；早期 detail 路徑 404，正式收集使用成功的整批介面。
- API 不提供儀器原始 timestamp、完整品質碼表與明確平均定義。本版不聲稱已取得這些資訊。
- 尚未長期持續運行、未在 Ubuntu runner 實跑、未驗證雲端 push 寫入權限及實際 GitHub 排程時間。

上述限制都不會以合成測站、sample 數值或插值補成真實觀測。

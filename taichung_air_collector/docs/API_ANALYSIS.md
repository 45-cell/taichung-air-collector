# aiR 空氣網資料取得分析

分析及驗證：2026-11-28–29（Asia/Taipei）。本紀錄只把實際網頁、原始 JavaScript、Playwright XHR 及成功 HTTP 回應當成證據。Sample 為使用者提供的格式參考，不作測站存在或數值真實性的證據。

## 網站實作與發現過程

1. `GET https://wot.moenv.gov.tw/`，HTTP 200，HTML 為 53,890 bytes。頁面有 JavaScript 必要聲明、72 小時時間軸、國家／政府微型／校園圖層及官方資料開放宣告連結。
2. HTML 設定 `layer_root='/Layer/'`，載入 `/bundles/js/index/common?v=ltRMhaXIh8Pg5EhVTAhDQLlV0ewWXfA0YSxcOTgR4aU1`，HTTP 200，1,949,602 bytes。完整檔留在本機忽略檔中，避免把第三方 bundle 一直加入 Git。
3. JavaScript `api_url.device_url` 指向內部 `http://10.0.18.30/api/v1/device/{type}?fields=lon,lat,desc,name`。瀏覽器實際透過公開的 `/Layer/get_json?url=...` 代理，而非直接連線該私人 IP。
4. 使用 Playwright + 系統 Chrome 無登入開啟網站，捕捉 Fetch/XHR。確實觀察到 `GET /Layer/get_json` 下載 `national_hr` 與 `iot&display=true`。真實請求見 [public_network.json](evidence/public_network.json)，原始陣列為 `network_003.json`、`network_004.json`。
5. 從前端 `load_from_api`、`proc_point_data` 與 `_auto_load` 驗證時間參數、五分鐘解碼及國家站整點處理；再直接連線各公開端點實測。本文未實測成功的功能均有明確註記。

原始檔 SHA256、下載檔大小及保存時間見 [manifest.json](evidence/manifest.json)。對應程式片段見 [source_excerpts.json](evidence/source_excerpts.json)。`runtime.json` 是頁面執行後的 `layer_root` 與 `api_url`，不是猜測 API 設定。

## 已驗證 HTTP 介面

全部使用 HTTPS GET、query string 參數，無 body，未使用登入 cookie、Authorization 或 API Key。實測 HTTP 200，JSON UTF-8。

程式送出下列一般 headers；不是聲稱全部皆為伺服器必要條件：

```text
Accept: application/json
User-Agent: TaichungAirCollector/1.0 (public research; hourly)
Referer: https://wot.moenv.gov.tw/
```

原始 response headers 另存每個 raw 的 `.meta.json`。不將網站 Google Maps 的公開前端 key 當成環境資料 API 憑證，也不複製到蒐集器。

### 測站清單

公開 URL：`https://wot.moenv.gov.tw/Layer/get_json`

唯一參數：`url`，依下表原樣 URL encode。

| 來源 | url 的值 | 實測全臺清單 | 臺中空間比對 |
|---|---|---:|---:|
| government | `http://10.0.18.30/api/v1/device/iot?fields=lon,lat,desc,name&display=true` | 11,999 | 1,387 |
| national | `http://10.0.18.30/api/v1/device/national_hr?fields=lon,lat,desc,name` | 92 | 8 |
| school | `http://10.0.18.30/api/v1/device/956` | 5,589 | 608 |

上述是實測快照，會隨來源異動。國家清單 92 筆，而觀測回應 `count=84`，兩者不是相同母體；不能據 `count` 製造 84 或 92 站的觀測。

government、national 回應是陣列，元素實際有 `_id,desc,lat,lon,name`。例如原始國家清單含 `_id='28'`、名稱豐原測站、經緯度 `(120.74252,24.256998)`；參見 `network_003.json`。校園清單另有 `project,projectType,type,attributes,updateTime,reference,display,manufacturerId,mobile,outdoor,location,adminDistinct` 等欄。`updateTime` 是站點 metadata 更新時間，**不當成觀測時間**。

清單無 pagination、next-link 或 cursor；`fields` 是網站所用的欄位投影，非 page size。資料全部一次回傳。若未來改成 envelope 或分頁，現有 schema 檢查會失敗，需要重新分析，不能假定已自動支援未知格式。

### 政府／國家觀測

公開 URL：`https://wot.moenv.gov.tw/Layer/get_device_data`

| 參數 | 值 |
|---|---|
| time | 臺灣當地時間 `YYYY-MM-DD HH:00` |
| type | `government` 或 `national` |

實際回應形狀：

```json
{"status":"success","speed":14.14,"count":9814,"data":{"2b6dfbca4":"13|13|13|12|11|10|10|10|19|3a|1c|17"}}
```

這是 `government_1h.json` 中實際的一個鍵，為節省篇幅只列一站；完整回應存於 evidence。`speed` 為來源傳回欄位，本專案未假定其單位。

`data` 的鍵是十六進位測站 ID，轉十進位後對應清單 `_id`，不把鍵當成另外一個站。字串以 `|` 分成從查詢整點起算的五分鐘時槽，通常最多 12 格。每格再以逗號切分：

- 第一項：PM2.5 十六進位整數；例如 `13` 為 19 μg/m³，`3a` 為 58 μg/m³。
- 第一項空：缺值，不能用 0 補齊；整個時槽空則不建立觀測紀錄。
- 共兩項：第二項是前端保存的 error／品質旗標，原樣記錄，不猜測碼表。
- 共三項：前端依 `[latitude, longitude]` 解析動態位置，本程式依該位置重新比對臺中市界線。

國家資料在實際回應常是 `c|||||||||||`，只整點一個時槽；其餘空格不展開成每五分鐘的「觀測」。曾出現 `status=success,count=84,data={}`，HTTP 成功不表示有任何觀測。

### 校園觀測

公開 URL：`https://wot.moenv.gov.tw/Layer/get_school_data`

| 參數 | 值 |
|---|---|
| time | `YYYY-MM-DD HH:00`，臺灣時間 |
| type | `school` |
| save | 目前小時 `N`、較早小時 `Y`；依網站前端行為 |

實測目前與較早時段皆為：

```json
{"status":"no_data"}
```

因此**沒有真實校園污染物數值交付**。校園成功回應的解碼是由前端 `proc_point_data` 分析：ID 仍十六進位、`|` 仍五分鐘，第一數值改用十進位小數；這一分支僅有明確標記的合成單元測試，不能宣稱成功取得實際校園觀測。

## 篩選、分頁、測站類型

這組經驗證的公開端點沒有在前端使用縣市、行政區或 bbox 參數。未發現可驗證的伺服器端臺中篩選能力，因此下載完整清單與單小時全臺資料，再以官方多邊形篩選；不加入推測的 county、district、lat/lon filter。

網站還有政府與民間感測器、校園兩種展示符號、國家站、VOC、風場、融合網格、CEMS、火點等圖層。VOC／風場／融合網格不是本專案的額外 PM2.5 實體站清單，也沒有冒充測站收入。校園說明區分中研院／教育部／LASS 與暨南大學／地方合作網路；此清單分類保留網站來源，不從站名推斷所有權。

前端 `set_device_layer` 在 `if (is_login === true)` 內建立 `nongovernmental` 圖層。登入頁限定公務機關人員；本專案不呼叫該分支，也不試圖繞過限制。這代表「民間站為 0」是公開可取得範圍限制，不能解讀成臺中沒有民間測站。

## 歷史與更新頻率

HTML 使用說明明示最近 72 小時。前端以目前時間減 71 小時設定時間軸起點，逐小時要求上面的觀測端點，解碼到五分鐘格。`_auto_load` 每 50 秒檢查一次，`next_interval=5`，政府及校園按五分鐘時槽更新；國家站註冊為小時更新。這是**網站取資料頻率**，不保證每個儀器／來源的實際更新週期，也不證明每格是五分鐘平均。

實測：

| 時段（臺灣時間） | government | national | school |
|---|---|---|---|
| 2026-11-28 22:00 | 取得非空壓縮觀測 | `success`、空 data | `no_data` |
| 2026-11-26 00:00（當時約 71 小時前） | 取得非空壓縮觀測 | 取得非空壓縮觀測 | `no_data` |
| 2026-11-26 02:00（正式回補） | 臺中 13,885 筆 | 臺中 6 筆 | `no_data` |

未實測 72 小時之外的可用保留期，不嘗試大量枚舉更舊資料。前端另有單站 chart URL 字串；早期嘗試該 detail 路徑未取得成功回應（404），未用於正式收集、未對其回傳 schema 作成功宣稱。正式歷史回補只用已成功驗證的整批小時端點。

觀測沒有每筆原始 timestamp；本程式依查詢小時及時槽位置建立來源的時間標籤。使用該 API 無法回復儀器真正秒級時間，也無法判斷政府格值是否是上游平均。故輸出不把時槽冒稱原始採樣時間；小時平均另存有效樣本數與方法。

## 官方界線與授權

[國土測繪中心資料集 7441](https://data.gov.tw/dataset/7441)公開資源為 TGOS 的 `鄉(鎮、市、區)界線1140318.zip`。實際 zip 有修補圖層 `Town_Majia_Sanhe` 與全臺 `TOWN_MOI_1140318`，必須取後者。擷取 `COUNTYNAME='臺中市'` 得到 29 區，透過 pyproj 從 EPSG:3824 轉 EPSG:4326，GeoJSON 供 Shapely covers 比對。

來源及 zip SHA256 在 `data/boundaries/source.json`，適用政府資料開放授權條款第 1 版。空氣網頁尾連至[環境部網站資料開放宣告](https://www.moenv.gov.tw/announcement/publicdeclare/913.html)。本專案保留環境部與原提供單位標示；第三方資料仍須依原條件使用。

## 網路／政策狀態

以公開介面、一般 GET、每秒至多一個序列請求執行，處理 429、Retry-After 及伺服器錯誤；不使用帳密，不存取受限圖層。`/robots.txt` 實際回覆 404（這不等於任何存取授權）。未發現這組介面公開的版本化契約、速率額度、可用性保證或完整品質碼表。未使用環境部其他 API 或民生公共物聯網作替代來源。

Python 3.13 在本環境遇到攔截 CA 的 strict 檢查錯誤，移除 `VERIFY_X509_STRICT` 後憑證鏈與主機名驗證仍啟用；production 預設不開這項相容選項。真正收集時所有成功 JSON 都留 gzip 與 HTTP metadata，沒有使用 sample 數值產生觀測。

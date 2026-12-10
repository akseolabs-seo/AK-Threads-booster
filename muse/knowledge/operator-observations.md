# Operator Observations（操作者第一手觀察）

> 服務模組：M6.3（演算法對齊）、`/topics`、`/review`
> 最後更新：2026-12-10

這個檔案收錄**帳號操作者本人**對平台實際行為的第一手、有日期的觀察。它是 `knowledge/algorithm.md` 的上游輸入：這裡的 dated 觀察會被整併進 algorithm.md 的規則與信號。

---

## 證據層級（Evidence Tiers）— 本知識庫的裁決順序

當來源彼此衝突時，一律照這個順序裁決，高層級壓過低層級：

1. **官方 Threads／Meta 一手資料** — 決定平台通用規則、eligibility 與產品表面。
2. **操作者第一手觀察** — 只對該帳號優先；必須有 account、post_ids、n、observed_metric、discovery_surface 與 alternative_explanations，否則是 hypothesis。
3. **可信產業媒體** — Social Media Today、Buffer、TechCrunch、Engadget 等。
4. **歷史 / 洩露資料** — Facebook News Feed 時代的洩露計分、專利。最低，只作脈絡參考，未在 Threads 驗證。

規則：帳號觀察可以推翻該帳號的舊假設，不能推翻官方平台通用規則。缺少上述證據欄位時標 `account hypothesis`，不可生成通用 multiplier 或硬紅線。

---

## 條目格式

每則觀察用以下欄位：

- **日期**：觀察成立的日期
- **Account / post_ids / n**：哪個帳號、哪些貼文、多少樣本
- **Observed metric / discovery surface**：實際變動的指標與可見來源面
- **觀察**：實際看到的分發 / 觸及行為
- **推論機制**：為什麼會這樣（假設，非定論）
- **Alternative explanations**：至少一個競爭解釋
- **信心**：低 / 中 / 高
- **狀態**：active（現行）/ superseded（已被更新觀察取代，保留供對照）

被 superseded 的條目不要刪，標記後保留——它本身是「平台又變了」的學習訊號。

---

## /topics 與 /review 的採集責任

- **/topics**：每月首次執行、或使用者說「更新演算法」時，做一次外部檢查（見 topics SKILL 的 monthly sync），把 tier 2/3 findings 寫回本檔，並標出它與 algorithm.md 哪條規則衝突。
- **/review**：當使用者在回顧時**主動提到平台行為變了**（觸及模式改變、某格式忽然沒量、回覆帶來新流量等），要追問細節並在本檔新增一則 dated 條目，然後提醒可據此更新 algorithm.md。

不要為了湊數捏造觀察。沒有新觀察就不寫。

---

## 觀察條目

### OBS-2026-07-01 · 陌生人優先分發（stranger-first）

- **日期**：2026-07-10（as-of 2026-07）
- **觀察**：目前粉絲曝光很低，feed 主要把貼文推給**陌生人**，以及「以前互動過、但沒追蹤你的人」。
- **推論機制**：分發從 follower graph 明顯往外推。「互動過但沒追蹤」是一個獨立且重要的分發層——他們是最溫的、最容易轉成粉絲的池子。
- **信心**：高
- **狀態**：active
- **證據狀態**：account hypothesis（缺 post_ids / n / discovery surface，不可升級成平台規則）
- **對 algorithm.md 的影響**：每篇文都要能對「零脈絡的冷讀者」成立（cold-reader test）；並把「互動過但沒追蹤」當成獨立分發層看待。與 2024-11「connected reach rebalancing」報導方向相反——平台行為又變了，以此 dated 觀察為準。

### OBS-2026-07-02 · 海巡（主動回覆別人）現在報酬很高

- **日期**：2026-07-10（as-of 2026-07）
- **觀察**：主動去回覆別人的貼文（海巡），能很便宜地把自己曝光給新受眾。
- **推論機制**：回覆會把你帶進別人貼文的受眾面；在 stranger-first 環境下，這是目前 CP 值最高的曝光槓桿。與 Mosseri 公開說法收斂：成長最快的創作者，回覆別人的量大約和自己發文的量差不多。
- **信心**：高（操作者觀察 + 官方聲明雙向支持）
- **狀態**：active
- **證據狀態**：account hypothesis（缺 post_ids / n / discovery surface；官方只支持 replies 對成長有價值）

### OBS-2026-07-03 · 每日更新型連載 / 挑戰貼文現在觸及很差

- **日期**：2026-07-10（as-of 2026-07）
- **觀察**：每日更新的系列 / 挑戰型貼文（「Day 17」「上集/下集」「第 N 篇」）現在拿不到量。
- **推論機制**：連載格式吃「粉絲連續性」——讀者要看過前面才懂。但在 stranger-first 分發下，「Day 17」落到零脈絡的冷讀者手上 → 停留壓力弱 → 演算法停止外推。依賴粉絲連續性的格式（每日挑戰、序列化分集、上集/下集）目前實質被降權。
- **信心**：中高
- **狀態**：active
- **證據狀態**：account hypothesis（缺 post_ids / n / discovery surface，不可宣稱格式被平台降權）
- **對 algorithm.md 的影響**：每篇文都要能獨立成立（standalone value），連載身分只能當加分層，不能當理解的前提。與 S14 題材新鮮度一致（不重複），但這裡談的是**格式的冷讀者可讀性**，不是題材疲勞。

### OBS-2026-12-01 · 2027 分發模型整理（操作者長文）

- **日期**：2026-12-08（as-of 2026-12）
- **來源**：操作者本人 Threads 長文 `https://www.threads.com/@darkseoking/post/DgrSstWE8Jl`（16 串）
- **觀察**：四層排名漏斗、LLM 語意召回與前兩句主題鎖定、24–36 小時慢熱與二次撈回、海巡回覆可被推給陌生人、正文外連降權風險、多樣性重排與 Topic Fatigue、社群與 1 個 Topic Tag、Account Status 健檢
- **推論機制**：長文引用平台公開功能與第三方資料（Buffer、MomentumHive），機制細節未經官方逐項確認
- **信心**：中
- **狀態**：active
- **證據狀態**：account hypothesis（缺 post_ids / n / discovery surface；只能指導行動，不能寫成平台保證或固定倍率）
- **對 algorithm.md 的影響**：新增〇之二節；R6 加正文外連風險提示（非紅線）；R9 加前兩句單一命題；S15、S16；P1 接球窗口拉長到 24–36 小時


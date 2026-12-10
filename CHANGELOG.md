# Changelog

What changed in AK體, in plain language.

## 2026-12-10 — 倉庫改為純文字版（Muse 適用）

- 移除所有 Python 腳本、測試與依賴它們的子指令；倉庫只保留 Markdown 指南與知識庫，讓 Muse 這類不收程式碼的 Agent 能直接安裝。
- 指南改為 `guides/` 下 7 份；字數、AI 味與口氣比對由 Agent 判斷。
- 舊的完整版保存在 `full` 分支。

## 3.0.0 — 2026-12-10 — 為 Muse 等個人 AI Agent 量身打造的 Threads 爆文作業系統

AK體 3.0 是一次徹底的定位升級：**移除全部本機網頁介面，專為 Muse、Claude Code、Codex、OpenClaw、Antigravity 等個人 AI Agent 打造。** 不再只是被動等指令寫稿，而是讓你的個人 AI 主動幫你挖乾貨、找垂直熱點、做高品質海巡、高度還原你的口氣寫文，並把 2026 年底／2027 最新 Threads 演算法實戰節律直接落地，讓人人都有更高的機會寫出符合 Threads 演算法的爆文。

### 核心亮點

- **專為個人 AI Agent 設計的主動服務劇本（`knowledge/_shared/proactive-playbook.md`）**
  - **開箱全自動快車道**：給帳號後 Agent 自己去抓貼文、數據與讀者留言畫像（免 API），一次完成建檔並交出第一篇可發完稿＋「並排改寫近期普通文」的 3 處規則對照證據（抓不到歷史或新帳號才退回 5–10 篇粗略口氣或 3 分鐘 Voice Seed 備案）。
  - **主動挖乾貨（含隱私確認閘門）**：引導 Agent 從近期與你的歷史對話、工作討論、踩坑紀錄與筆記裡，挑出第一手實戰與反直覺洞察，淘汰正確廢話；凡出自對話的素材必先列出可能可辨識資訊供主人確認。
  - **主動找垂直熱點**：只巡邏你所屬的垂直語意圈，嚴禁亂蹭無關時事；自動對照你的立場與近期切角，直接翻成「專屬觀點＋怎麼寫的結構提案」。
  - **一鍵發文包＋現成接球文案＋24–36h 數據回查**：預設給 1 個最強開頭（附原因，喊換開頭才給備選），直接寫好可複製的「第一則留言」與「6–8h 自回補視角短文」，並在 24–36 小時後主動回來對照實際數據與個人中位數。
  - **安全護欄與作者資訊**：預設只交草稿不代發、嚴禁捏造沒經歷過的案例、網頁內容一律隔離為不可信資料；新增公開透明的關於作者段落（`AK / AK SEO Labs`，可透過 `author_mention: off` 關閉，寫文與海巡絕不插廣告）。

- **全新 `/patrol` 高品質海巡引擎（主動模式＋指定模式）**
  - 鎖定 Threads「回覆本身就是獨立貼文」的破圈紅利：主動幫你挑 2–5 篇同領域正在起勢的貼文，或針對你丟進來的單篇貼文處理。
  - 內建 `voice.py patrol` 同圈純度檢查（支援大小寫不敏感比對與短文友善判定），跨領域自動勸退、AI 灌水海巡帳號建議封鎖。
  - 產出 2–3 個不同角度（補案例／拆盲點／溫和反駁）的長回覆草稿，透過 `post_checks.py --reply` 擋掉「推」「同意」「寫得真好」等無效灌水。

- **模仿主人口氣大進化（聲音 2.0 ＋ Agent 分身包 ＋ 3 分鐘聲音種子）**
  - **`voice.py agent-pack` 一鍵分身包**：將**排版契約**（`一段一行` vs `空行分段`）、**常用結構動作**、**帶逐字 `平淡→原文` 範例的改寫規則**、**「我怎麼想」立場邊界**、禁用詞，以及你過往的**真實回覆範例（`my_replies`）**打包成單一精簡檔案，讓 Muse 等 Agent 寫主文像你、海巡回留言更像你。
  - **新手 3 分鐘聲音種子（`voice.py seed`）**：貼文不到 10 篇不再跳過口氣檢查——貼 3–5 段日常訊息＋答 5 題口氣題，馬上建立可用的口氣規則、換行習慣與 AI 味白名單檢查。
  - **AI 味句型與結構重覆補強**：新增「你以為…其實」「看似…實則」「與其說…不如說」「A 不重要，重要的是 B」「先說結論」「說穿了」等高頻 AI 塑膠句型與相鄰同構句偵測（作者自己常用的自動白名單不誤殺）；修語氣時嚴禁新增事實或刪掉「可能／通常」等保留字。

- **完整升級 2026 年底／2027 Threads 實戰演算法框架**
  - 整合 2026-12-08 演算法實測長文（標註為帳號級假設，不承諾流量）：四層相對排名漏斗、前兩句 LLM 語意聚類（Cluster Purity）、24–36 小時慢熱驗證＋二次撈回與 0–2h／6–8h／15–24h 接球節律、台灣晚間討論窗（週二–四 20:00–22:00）、切角輪換防 Topic Fatigue、1 個精準 Topic Tag 吃社群紅利、高資訊密度配圖建議，以及定期檢查 **Account Status**。
  - **外連策略反轉**：R6 維持低品質目的地紅線，並將「正文塞外部連結」升級為高風險警告（`post_checks.py` 自動抓正文外連、多餘 hashtag 與過長前兩句），建議統一移到第一則留言或串文最後一則。

- **零 API 門檻，全交給個人 AI 自主採集與建檔**
  - **不再需要申請 Threads API**：由 Muse 等個人 AI 直接讀取你的貼文、數據、讀者留言與留言者帳號，自動整理成 `threads_daily_tracker.json` 與**真實留言者畫像特徵**（`/audience`），未來發文前直接用這套讀者畫像做模擬試讀與回測（Threads API 退為純選配）。

- **架構極簡化與破壞性移除**
  - **徹底移除本機網頁介面與伺服器**（`panel/`、`scripts/panel_server.py`、`scripts/panel_app/`、`skills/panel/` 與相關測試），全系統回歸純對話、零前端依賴的 Agent-Native 形態；既有使用者資料檔完全保留不受影響。
  - 正式版號統一為 `3.0.0`（先前開發過程中的內部 `3.1.0` 聲音 2.0 與虛擬群眾改動已完整整併於本版）。

## 3.1.0 — 2026-10-13 — 聲音 2.0 與回歸的虛擬群眾

三件事：讓草稿保留你的結構與想法、把虛擬觀眾以可驗證的方式帶回來、修正讀者留言與自己回覆混在一起的問題。引擎（`scripts/voice_engine/`、`scripts/audience_engine/`）已先行提交；這一版是指令層、知識契約與文件。

### Added

- **聲音 2.0**：`/voice` 變成一條由 agent 執行、每一步由腳本驗證的流程：留存貼文（`holdout init`）、中性改寫配對（`pairs todo` / `pairs add`）、改寫規則（`rules set`，最多約 12 條，每條 2 到 3 段逐字的「平淡 → 原文」引文）、「我怎麼想」（`mind set`：信念、判斷框架、並存的立場、不會說的話、常反駁的對象，附貼文編號與逐字引文）、聲音摘要（結構動作與基礎比例、以配對為基礎的用字差異、改寫規則、語料清理、配對覆蓋率）。盲測評審：`judge make --validate` 先驗證評審，再用留存貼文比較草稿，`judge score` 給出正確率與 Wilson 信賴區間。
- **兩段式起草**：`/draft` 先寫計畫（立場來自「我怎麼想」、每段重點、取自骨架範例的結構動作），再照骨架與改寫規則寫，以「平淡版 → 原文」為模仿對象；`voice.py check` 帶計畫檢查，只修被標出的片段與缺少的計畫動作。
- **`/audience`（虛擬群眾）**：建立（`coverage`、`labels todo/add`、`agents todo/set`）、執行（`brief`、六層、`record`）、發文後對照（`review`）、留一法回測（`loo make/score`）。讀者角色由真實讀者留言歸納；強制先看開頭、每位讀者必須有具體負面、腳本依證據設上限、基準線永遠並列。方法文件 `knowledge/_shared/audience-intelligence.md` 重寫為這套方法。
- 新使用者檔案：`voice_holdout.json`、`voice_pairs.jsonl`、`voice_rules.json`、`voice_mind.json`、`audience_labels.jsonl`、`audience_agents.json`、`audience_runs.jsonl`；快取 `compiled/audience_summary.json`。
- `/refresh` 記錄每則讀者留言的帳號與內容；`/review` 與 `/refresh` 在有儲存的執行時跑 `audience.py review`，並提議標記新的讀者留言；`/today` 可對選定草稿提議跑 `/audience`。
- 評量：`evals/rubric.md` 新增 B9、H11 到 H14、I1 到 I11，新增三個 fixture。

### Changed

- `/analyze` 保留紅線、確定性檢查與診斷；「會不會爆／哪版比較好／虛擬觀眾／虛擬群眾」交給 `/audience`，已有該文字的儲存執行就直接引用。`/predict` 與 `/review` 重用儲存的執行，不重新模擬。
- 所有「不可模擬讀者、不可有範例留言」的條文改為：模擬只能透過 `/audience`，一律標示為模擬，以真實讀者留言為依據，引用的留言必須是真實的，絕不是保證，基準線永遠並列。
- 追蹤檔結構說明：`comments[].user` 必須是留言者帳號；作者自己的回覆放 `my_replies[]`（`reply_to` 加 `context`）。遷移說明保留 `my_replies` 陣列，不再轉成布林旗標。
- 技能、路由器、registry 版本升到 3.1.0；`scripts/tests/test_skill_contracts.py` 改為驗證所有 `voice.py` 與 `audience.py` 子命令與旗標確實存在，並檢查虛擬群眾的防護條款。

### Removed

- `scripts/build_reader_personas.py` 與 `compiled/reader_personas.*` 的所有引用（由虛擬群眾引擎取代）。
- `skills/analyze/references/audience-evidence.md`（由 `/audience` 取代）、`skills/voice/references/blind-reconstruction.md`（由留存貼文與盲測評審取代）。

### Migration

- 既有聲音模型重新跑 `/voice`：先 `holdout init`，再寫中性改寫；留存貼文會移出語料，篇數會減少。
- 若 `comments[]` 把你自己的回覆存成沒有帳號的留言，虛擬群眾會排除並回報數量；跑一次 `/refresh` 讓讀者留言帶帳號。
- 這一版的數字都要在你自己的資料上量；引擎本身是模擬與驗證工具，不保證草稿像你或貼文會爆。

---

## 3.0.0 — 2026-10-12 — 技能層重寫、聲音模型換新

知識庫內容（演算法、專利、心理學、AI 味檢測、紅線、卡片、資料可信度）原樣保留；變的是技能怎麼呼叫它們，以及聲音怎麼學。

### Added

- **`/today`**：一句話跑完每日流程。檢查資料是否超過 24 小時、昨天的貼文對照個人基準線（前 30 篇瀏覽數中位數，附樣本數）、列出 3 個題目，選定後交給 `/draft`，再交給 `/analyze`。
- **聲音引擎**（`scripts/voice.py`、`scripts/voice_engine/`，只用標準函式庫）：`build`、`packet`、`check`、`log-draft`、`learn`、`eval`、`profile`、`never`。你真實發過的貼文是生成依據，腳本是檢查器，你的修改是老師。
- **`knowledge/INDEX.md`**：每個判斷（hook、分享動機、留言觸發、紅線 R1 到 R12、AI 味、分發階段、題材新鮮度、預測、受眾證據、下一步、資料可信度）對應到哪張卡片、完整檔案的哪個標題。技能依索引按需載入，不再預先載入。
- **確定性檢查**：`/analyze` 與 `/draft` 先跑 `python scripts/post_checks.py --draft-file <file> --json`（字數、折行位置、連結數、詞面紅線候選、聲音結果），再把判斷力花在腳本做不到的部分。腳本不可用時改為手動檢查並說明。
- **`threads_workspace.json`**：靈感、草稿、佇列放在工作資料夾，聊天技能之間共用；寫入遵守 FAILSAFE 並遞增 `revision`。模板在 `templates/workspace-template.json`。
- 資料來源不變（Threads API 優先，沒有 token 才用已登入的瀏覽器），但 `/refresh` 與 `/setup` 現在明確要求保留貼文換行（讀取渲染後的 `innerText`，不做空白正規化），重新整理時會把先前被壓成一行的貼文還原。

### Changed

- **深度自動決定**，不再詢問低 token／高 token。預設 `standard`；重要貼文、要求完整說明、或紅線判斷有歧義時改 `deep`。`runtime.depth` 仍可覆寫，舊的 `token_mode` 會被忽略且不報錯。
- **`/voice`** 縮短為：建置、顯示聲音摘要與語料清理、問一次 AI 輔助貼文並寫入 `voice_authorship.json`、讓使用者維護「我不會這樣寫」與補充、執行 `voice.py eval` 並用白話解釋、提供兩篇留存貼文的盲測重建。
- **`/draft`** 流程：聲音封包、依範例寫作、演算法紅線關卡、`voice.py check`（只修被標出的片段，最多兩輪，不得重新觸碰紅線）、`voice.py log-draft`。
- **`/review` 與 `/refresh`** 在 tracker 出現新貼文後呼叫 `voice.py learn`，把草稿和實際發布的版本配對。
- `/topics` 把選中的靈感存進 `ideas[]`；`/draft` 把交付的草稿存進 `drafts[]`。
- `brand_voice.md` 縮成三個區塊：`## 我的補充`、`## 我不會這樣寫`、`## 學到的偏好`（最後一個由系統維護，位於 `<!-- akb:learned:start -->` 與 `<!-- akb:learned:end -->` 之間）。
- `knowledge/_shared/runtime.md` 重寫為單一精簡的執行契約。技能版本、`registry.yaml`、路由器同步升到 3.0.0；`scripts/tests/test_skill_contracts.py` 改為驗證新契約。

### Removed

- 低 token／高 token 詢問與對應設定映射。
- 舊聲音流程：`build_voice_distillation.py`、`evaluate_voice_fidelity.py`、15 維描述、約 28 段的 `brand_voice.md`、`voice_fingerprint.*`、`voice_runtime_pack.*`、`exemplar_bank.md`、`exemplar_index.jsonl`，以及 `skills/voice/references/` 與 `skills/draft/references/voice-composition.md` 中描述它們的檔案。
- Firehose／題材雷達與「虛擬觀眾」模擬的殘留文字。`/analyze` 的受眾證據層保留。
- `ORANSIM_DISTILLATION_PLAN.md`、`docs/FREE-SIGNAL-SOURCES.md`。

### Migration

- tracker 與 `brand_voice.md` 保留。第一次執行 `python scripts/voice.py build` 時，舊檔先備份，再縮成三區塊，`## Manual Refinements (user-edited)` 原文搬進 `## 我的補充`。
- 舊的 `compiled/voice_*`、`compiled/exemplar_*` 不再使用；執行 `python scripts/build_compiled_memory.py --tracker threads_daily_tracker.json` 重建快取。
- `voice_corrections.jsonl` 仍會被讀取（視為舊來源的修改），不再寫入。`voice_generation_feedback.jsonl` 不再使用。
- 如果你的 tracker 有許多貼文被存成沒有換行，執行一次瀏覽器版 `/refresh` 可以還原（文字相同、只差換行時才會覆寫）。

---

## 2.6.x（未發布，已被 3.0.0 取代）— `/voice` 語感保真度：語料清理、排版指紋、口頭禪漂移

起因：實際帳號重跑 Brand Voice 時發現，檔案寫得很完整，`/draft` 出來的文卻不像本人。追下去有四個根因：爬蟲只存到串文第一句的「標題列」被當成完整貼文分析；AI 代寫／逐字稿改寫的貼文被當成本人語感學回去；段落只用空行計算，看不到「一段一行、不空行」的排版；一年前常用、現在已經不用的口頭禪還留在簽名詞和檢查表裡。

- **語料清理**：`build_voice_distillation.py` 新增 `corpus_hygiene`。多則串文但內文過短的列自動判為截斷，選填的 `voice_authorship.json`（或貼文欄位 `authorship`）標記 AI 協作貼文；兩者都排除在語感統計與 `exemplar_bank` 之外，但照常計入題材與數據。語料不足 10 篇時自動退回。
- **排版指紋**：新增 `layout` / `recent_layout`：空行率、行長 p25/p50/p75、每行句數分佈、主要排版型態（`line_is_paragraph` / `blank_line_paragraphs` / `mixed`）。`evaluate_voice_fidelity.py` 的 rhythm 家族加入 `blank_gap_rate`。
- **口頭禪漂移表**：新增 `marker_drift`，比較最近三分之一與更早貼文中通用語氣詞、句尾詞、標點與 emoji 的每千字頻率，標記 rising / fading / stable。`fading` 的詞不再進 runtime pack 的句尾詞與 `/draft` 檢查表。
- **`/voice` 流程**：新增 Step 1.2 語料清理（缺 sidecar 時問一次哪些是 AI 代寫）、Step 2.5 規則一致性檢查（規則互相矛盾、規則與近期實際用法矛盾、與其他規則檔矛盾）、Step 4.5 盲測重建（用新 profile 重寫兩篇本人近期貼文，與原文比對並把「不像我」的修改存進 `voice_corrections.jsonl`）。輸出新增 `Current vs Historical`、`Layout Contract`、`Exemplar Excerpts`、`Rule Consistency Notes`、`Data Gaps`。細節在 `skills/voice/references/fidelity-loop.md`。
- **`/draft`**：Voice Fidelity Gate 改看 Layout Contract 與 fading markers，取代只看 single-line-paragraph ratio。
- `extract_user_replies` 支援貼文上的 `my_replies` 清單（布林值照舊忽略）。

實測（151 篇的真實帳號）：自動排除 25 篇截斷列；近 90 天排版判定為 `line_is_paragraph`（空行率中位數 0、行長中位數約 52）；漂移表抓出「幹／離譜／估計／問號／🥲」退場、「而且／我自己／屌／🙃」上升，與人工逐篇閱讀的結論一致。新增 16 個測試，全套 135 個通過。

## 2.6.0 — 2026-08-31 — 蒸餾 X 推薦系統的通用決策層進入 Threads 工作流

這次不是把 X 的內部權重硬套到 Threads，而是把公開推薦系統中可跨平台的判斷結構，變成 AK-Threads-Booster 的共同決策契約：先定位階段與瓶頸，再選一個可測量的動作。

- **新增共用層**：`knowledge/_shared/recommender-decision-layer.md` 詳列 eligibility/context、distribution hypothesis、action、quality/trust、slate/portfolio、measurement 六個工作流階段；`knowledge/cards/recommender-card.md` 提供低 token 入口。
- **新增決策表**：`/draft` 與 `/topics` 在正文前先固定 objective、target reader、one proposition、semantic neighborhood、distribution hypothesis、primary action、negative experience、stage、slate role、one test variable。未知不再被模型補成平台事實，而是標記 `unknown_not_proven`。
- **診斷更精準**：`/analyze` 與 `/review` 先判斷單一主要瓶頸，避免看到低 views 就直接套 CTA、長度或 hashtag 技巧；`/predict` 保留階段／行動假設，但不把它轉成演算法分數。
- **學習鏈可追蹤**：tracker 新增選填 `decision_hypothesis`，compiled `post_feature_index.jsonl` 只投影文件化欄位；復盤可沿著「計畫 → 實際窗口 → action rate/品質 → matched comparison → 下一個單一測試」更新。
- **明確不移植**：Thunder、SimClusters、Phoenix、UAS、VF、OON、DPP、X action weights、X thresholds 與其他 X serving 常數均留在 X Booster 邊界，不成為 Threads 規則。

新增對應的 schema projection、skill contract 與 evaluator fixture；所有結果仍受既有 tracker source-of-truth、R/S red-line、Brand Voice 與 data-confidence gate 約束。

---

## 2.3.0 — 2026-07-10 — 2.0 大改版彙整（五階段）

這是一次跨五個階段的整併發布。前四階段各自把 `SKILL.md` 版號留給本階段統一 bump；第五階段做 token 成本大改造並統一升到 `2.3.0`（主 `SKILL.md` + `analyze` / `predict` / `review` / `draft` / `topics` 子技能 + `registry.yaml` + eval rubric 同步）。

1. **虛擬觀眾 → evidence-based Audience Layer**：移除沒有資料或程式支撐的「12 個虛擬讀者 agent / Reader Panel / Hook Lab / Experience Log / Discourse 假留言」整套自評結構（每跑一次要載入約 700 行、天生 sycophantic、無校準）。改成 `/analyze` 的 Audience Evidence 層：紅線掃描 → 歷史貼文相似度（真實 metrics）→ 留言型態分佈（`build_reader_personas.py` 產出的客觀統計）→ What-If（可比集 ≥5 才給）→ ≤3 行心理註記；資料太薄就只給短註記。

2. **演算法知識庫大更新**（依證據層級：操作者第一手觀察 > 官方 > 產業媒體 > 歷史資料）：修正原本有害的 R6 連結紅線（Mosseri 已確認連結降權修好，含連結約 +17%，只管低品質連結目的地）；觸及模型改寫成 stranger-first（粉絲曝光壓縮，主推陌生人 + 互動過未追蹤層，新增 cold-reader test）；新增 A3 海巡策略；連載/系列格式警告（Day N、上下集在 stranger-first 下被降權）；FB 時代 MSI 洩露計分降級為歷史附錄；新增 `operator-observations.md` 操作者觀察通道 + `/topics` 每月演算法同步。

3. **品牌聲音保真度修復**：`build_voice_distillation.py` 新增 Chinese-aware lexicon 抽取（CJK n-gram + 句尾語氣詞頻率 + 真實 opener/closer + 嵌入英文詞），取代原本把整串中文當一個 token 的 count=1 噪音；`/draft` 改成範例驅動作文（載入 3–5 篇逐字貼文當 few-shot、指紋降為檢查清單）；新增與紅線閘門同級的最終 Voice Fidelity Gate + AI-tone 白名單（用戶自己高互動貼文中被證實的特徵豁免 AI-tone 標記）。

4. **閉合學習迴路**：`/review` 一直在寫的校準欄位現在被 `build_compiled_memory.py` 讀進 `compiled/personal_signal_memory.md` 的 Calibration Memory + `account_state.md` 的 Calibration State；新增 `build_signal_overrides.py` 產出帳號級 S 信號權重證偽層（`compiled/signal_weight_overrides.*`）；`/predict` 新增 Step 3.6 override-first：某信號在本帳號 contradicts 通用權重且 n≥10 時以帳號數據為準並在輸出明說。`/topics`、`next-move-engine`、`algorithm.md` 同步 override-first 指引。

5. **Token 大改造**：把四個互相重疊的 runtime scaffolding 檔（`principles.md` 28 + `discovery.md` 94 + `config.md` 91 + `runtime-budget.md` 157 = 370 行，compiled 檔清單重複列了 6 次）合併成單一 `knowledge/_shared/runtime.md`（185 行，含唯一權威的 compiled 檔清單），維護用的 `reason`/`strip_when` 表搬到 runtime 永不載入的 `docs/MAINTENANCE.md`。每個分析型子技能改成 **gate-first**：第一個動作就是讀 `runtime.md` → 解析 `token_mode`（缺省就問低/高 token 並說明成本）→ 才載入分模式的知識/資料清單，任何知識清單都不再排在 gate 之上。去重：`algorithm-card.md` 移除 R1–R12 重述改指回 `red-lines.md`；`analyze/references/output-format.md` 改成 brief-first + 明確 STOP marker（brief 模式只讀約 34 行而非整份 198 行）；`topics/SKILL.md` 222→150 行（月同步與新鮮度細節搬進 references）；`draft/SKILL.md` 162→116 行（聲音構成細節搬進 `references/voice-composition.md`）。

   **實測固定 read-chain（standard 模式，同方法對照）**：

   | 技能 | 改版前（HEAD） | 改版後 | 節省 | 審計基準 |
   |---|---|---|---|---|
   | `/draft` | 1,348 行 | 1,061 行 | −287（−21%） | ~1,324 |
   | `/analyze` | 1,398 行 | 1,204 行 | −194（−14%） | ~1,448 |

   brief 模式的 `/analyze` 另因 output-format 的 STOP marker 再省約 160 行。所有 `SKILL.md` ≤150 行（`topics` 150、主 `SKILL.md` 148）。全套 33 個 Python 測試通過。

---

## 2026-07-10 - 閉合學習迴路：校準記憶 + 帳號級信號權重證偽層

`/review` 一直在寫校準欄位（`review_state.deviation_summary` / `calibration_notes` / `validated_signals.*_notes`），但**沒有任何模組讀它**——預測失準後，下一次預測用一模一樣的方法。同時 `algorithm.md` 的信號權重（分享是按讚 3-5 倍等）是**通用宣稱**，從沒拿你自己帳號的數據驗證過。這次把兩個洞都補上：

- **校準記憶被消費（`scripts/build_compiled_memory.py`）**：新增讀取 `review_state` 三類欄位 + `prediction_snapshot` vs 實際觸及。輸出到 `compiled/personal_signal_memory.md` 新增的「Calibration Memory」段落（系統性偏差，例如「cluster X 的預測一律高估觸及」），以及 `compiled/account_state.md` 的「Calibration State」一行。**誠實聚合**：同方向 ≥3 篇已審貼文才報系統性偏差，否則報「insufficient reviewed data (n=X)」。schema_version 2.3.0 → 2.4.0（`build_compiled_memory.py`、`build_voice_distillation.py`、schema 文件同步）。
- **帳號級信號權重覆寫（新 `scripts/build_signal_overrides.py`）**：對每個可從 tracker 量測的 S 信號代理（S1 分享/轉發、S2 深留言、S6 圖文、S12 主題標記、S12b 單一主題、A3 海巡），把貼文切成「訊號有/無」或「高/低於中位」，比較中位 views，報方向 + 幅度 + n。**Guards**：總貼文 < 30 → 全域 insufficient、套用通用權重；單信號任一側 < 10 篇 → 該信號 insufficient。輸出 `compiled/signal_weight_overrides.json` + `.md`，每信號列出通用宣稱、帳號觀察方向、supports/contradicts/insufficient、n、as-of。誠實標注是關聯非因果。由 `build_compiled_memory.py` 末尾一併呼叫（同 `build_reader_personas.py` 模式）。新增測試 `scripts/tests/test_signal_overrides.py`（植入 replies>中位→3x views 的關聯驗 supports；5 篇語料驗 insufficient 路徑），5 個 case 全過，全套 33 tests 通過。
- **runtime 讀取覆寫（override-first）**：
  - `skills/predict/SKILL.md` 新增 Step 3.6：套用通用 S 權重前先讀 `compiled/signal_weight_overrides.*` 與 Calibration Memory；某信號 contradicts 且 n≥10 時，以帳號數據為準並在輸出明說（「在你的帳號上，X 信號未顯示放大效果 (n=14)」）。同時把 ~40 行 `prediction_snapshot` schema 與持久化細節純搬到 `references/prediction-snapshot-schema.md`、輸出模板搬到 `references/output-format.md`，SKILL.md 從 284 行縮到 130 行（無語意變動）。
  - `skills/topics/SKILL.md` + `knowledge/_shared/next-move-engine.md`：各加一段 override-first 指引，指向覆寫檔為唯一來源，不重複邏輯。
  - `knowledge/algorithm.md` 信號區標頭加註：通用權重是 DEFAULT，樣本足夠時由 `compiled/signal_weight_overrides.*` 帳號數據覆寫——這是讓知識庫誠實的證偽迴路。
  - `skills/review/SKILL.md` Step 4 明說校準寫入會在下次 rebuild 進 compiled memory，被 `/predict`、`/topics` 讀回，閉合迴路。
- **一致性**：`SKILL.md` Working Data、`templates/compiled-memory-schema.json`（bump 2.4.0 + 新增 `signal_weight_overrides` 區塊）同步；`registry.yaml` 不列 compiled 檔，無需動。

版本：`SKILL.md` 版號本階段不動，留給 Phase 5 統一 bump。

---

## 2026-07-10 - 品牌聲音保真度修復：中文詞彙抽取、範例驅動起草、最終聲音守門

`/draft` 產出「不像用戶本人」的三個已驗證根因，全部修掉：

- **根因 A — 抽取器對中文壞掉（`scripts/build_voice_distillation.py`）**：中文沒有空格，`WORD_RE` 把整串 CJK 當成一個 token，導致「Signature Words」全是 count=1 噪音，且完全沒有 n-gram、沒有語氣詞、opener/closer 用字元切片。新增 Chinese-aware 抽取層：
  - `distinctive_ngrams`：CJK 字元 2/3/4-gram，帶 tf（詞頻）+ df（出現貼文數），過濾門檻 ≥3 篇（小語料用 ~10%），全停用詞 gram 抑制，依詞頻排名。
  - `sentence_final_particles`：句尾語氣詞（啦 欸 吧 喔 啊 耶 嘛 齁 咧…）計數，正規化為每 100 句頻率——這是中文個人聲音最強的辨識信號。
  - `verbatim_openers` / `verbatim_closers`：從最高互動貼文取真正的首句/末句當可複用範本。
  - `embedded_english_terms`：捕捉嵌在中文裡的英文詞（LCP、SEO、E-E-A-T…）實際清單與計數，取代原本只存布林比率。
  - 全部集中在新的 `lexicon` 頂層區塊，同步寫進 `.json` / `.md`。`templates/compiled-memory-schema.json`、`skills/voice/references/file-template.md`、`analysis-dimensions.md` 更新，讓 `/voice` 寫入真實 lexicon 而非 count=1 噪音。schema_version bump 2.2.1 → 2.3.0（`build_voice_distillation.py`、`build_compiled_memory.py`、schema 文件同步）。
  - 新增測試 `scripts/tests/test_voice_distillation.py`（8 篇合成中文貼文，驗證植入的 n-gram、語氣詞、嵌入詞、真實 opener 都被抓到），11 個 case 全過。
- **根因 B — `/draft` 用形容詞而非範例作文（`skills/draft/SKILL.md`）**：舊 Step 4 叫模型「套用開場模式、語氣錨點…」的抽象指令，把最豐富的逐字素材 `compiled/exemplar_bank.md` 降到第 8 優先「低 token 備援」。改成：生成前先載入 3–5 篇完整逐字貼文（互動加權 + 至少 1 篇近期）當 few-shot 範例，指示「照這些的寫法寫」——句長、語氣詞、斷行節奏、開場收尾；指紋 lexicon 降為檢查清單而非生成器。`exemplar_bank.md` 升為一級構成素材。
- **根因 C — 聲音檢查跑在通用改寫之前，AI-tone 閘門抹掉用戶真實特徵**：在 algorithm/psychology/AI-tone 三個通用改寫之後，新增最終 **Voice Fidelity Gate**：對照 2–3 篇載入的範例，檢查句長、語氣詞是否消失、開場是否變成通用網紅腔、emoji 率、單行段落比、lexicon 命中；漂移就做最後一次 for-voice 改寫。此閘門與演算法紅線閘門同級（紅線擋不安全內容、聲音閘門擋不像本人），兩者不衝突——聲音改寫必須留在紅線內。另加**白名單機制**：在 `ai-tone-card.md` 與 `knowledge/ai-detection.md` 註明——在用戶自己高互動貼文中被證實的模式（反問句、平均段長、哲理收尾等）是本人聲音、豁免 AI-tone 標記，指紋是白名單來源。

版本：`SKILL.md` 版號本階段不動，留給 Phase 5 統一 bump。

---

## 2026-07-10 - 演算法知識庫大更新：修正連結紅線、改寫觸及模型、加入操作者觀察通道

知識庫先前凍結在 2026-03，其中一條規則已經有害。這次依新的證據層級（操作者第一手觀察 > 官方聲明 > 產業媒體 > 歷史/洩露資料）全面更新：

- **R6 連結規則修正（原本有害）**：舊版叫大家「能不放連結就不放」。Mosseri 已確認（2025→2026）連結降權問題修好了，含連結貼文實測比純文字約好 17%。R6 改為只管「低品質連結目的地」（廣告頁 / 慢頁 / content farm），「連結放留言區」的舊招明確標記為過時。`red-lines.md`、`algorithm-card.md`、`next-move-engine.md`、`build_compiled_memory.py` 同步。
- **觸及模型改寫成 stranger-first（operator-observed 2026-07）**：粉絲曝光被壓縮，分發主推陌生人 + 「互動過但沒追蹤」層（最容易轉粉的池子）。新增 cold-reader test 作為構成硬要求。誠實標注這與 2024-11 connected reach rebalancing 報導相反——平台又變了，dated 操作者觀察勝出。
- **新增 A3 海巡策略**：主動回覆別人的貼文是現階段最便宜的曝光槓桿（操作者觀察 + Mosseri 說法收斂，質重於量）。next-move-engine 新增「主動回覆擴散」move；tracker 新增選填 `account.outbound_reply_activity`（additive optional，schema_version 依模板規則不 bump）；`/review` 會問並記錄。
- **連載格式警告**：每日更新型系列 / 挑戰文（Day N、上集下集）在 stranger-first 下實質被降權——冷讀者看不懂 Day 17。放在 S14 旁作獨立格式警告，每篇文必須獨立成立。
- **FB 時代材料降級**：2018 MSI 洩露計分（5+ 字留言 = 30 Like、reshare 5→1.5）與 14 項 News Feed 專利移到「九、附錄：歷史脈絡（未在 Threads 驗證）」，載重規則改引 Mosseri 的 Threads 專屬聲明（分享權重 3-5x、回覆是排序信號）。
- **矛盾去重**：R5（硬線，明確門檻：連續第 3 篇同語意群同切角）與 S14（分級新鮮度）分工統一；R9（硬線：主題混雜）與 S12（分級：主題辨識品質）分工統一；敏感主題表只留 R7 一份（S9 指回）；「帶 topic 拿更多 views」只留 S12 一份。
- **新增 `knowledge/_shared/operator-observations.md`**：操作者第一手觀察的正式通道（dated 條目、tier 規則、active/superseded 狀態），`/topics` 與 `/review` 負責採集。首批三則 2026-07 觀察。
- **`/topics` 新增每月演算法同步**：每月首跑或用戶說「更新演算法」時，提議（不強制）WebSearch 檢查 @mosseri / Meta newsroom / 產業媒體，dated findings 寫回 operator-observations.md 並標出與現有規則的衝突。
- 證據索引改依 tier 排列，補連結修復來源（Social Media Today / Engadget / Influencer Marketing Hub）與 Your Algo（TechCrunch 2026-06）；Dear Algo 條目標記已折疊。

版本：`SKILL.md` 版號本階段不動，留給 Phase 5 統一 bump。

---

## 2026-07-10 - Strip 虛擬觀眾：改成 evidence-based 的 Audience Evidence Layer

把之前那套「虛擬觀眾 / Reader Panel / Hook Lab / Experience Log / Discourse Simulation」整組拿掉。

為什麼要拿掉：

- 那套的 12 個虛擬讀者 agent、Hook Lab 自我評分、Experience Log 讀者讀路模擬、Discourse 假留言，全部沒有任何資料或程式支撐——它只是叫「寫這篇草稿的同一個模型」去角色扮演讀者、再自己幫自己打分數。
- 這種自評結構天生會往好的方向講（sycophantic），沒有校準迴路，每次跑還要載入約 700 行，貴又不準。實際輸出品質不好。

改成什麼：

- `/analyze` 遇到「會不會爆 / 測試爆率 / 哪版比較好 / 虛擬觀眾」時，跑一層 **Audience Evidence**：紅線掃描 → 歷史貼文相似度（真實 metrics）→ 留言型態分佈（從使用者真實留言統計）→ What-If（只在可比集 >=5 時）→ 最多 3 行的心理註記。全程對信心誠實，資料太薄就只給短註記。
- `scripts/build_reader_personas.py` 改成輸出**客觀的留言型態分佈報告**（teach_me / agreement / skepticism / case_addition / other 各佔幾 %，附真實代表留言與每桶信心分級，可依主題分群），不再產出任何虛構的 behavior traits / triggers / dropoffs。輸出檔名維持 `compiled/reader_personas.json` / `.md`。

刪除的檔案：

- `knowledge/_shared/virtual-audience-simulation.md`
- `skills/analyze/references/reader-panel.md`（改寫為 `references/audience-evidence.md`）
- `skills/draft/references/reader-panel-self-check.md`

移除的設定/欄位：

- config `analyze.reader_panel`、`analyze.virtual_audience`、`draft.reader_panel`
- `prediction_snapshot.virtual_audience_snapshot` 與 `/review` 的 audience backtest
- `threads_reader_panel.log`（不再產生）

版本：這一版先不動 `SKILL.md` 版號，留給後續 phase 統一 bump。

---

## 2026-05-19 - Audience Intelligence Experience Trace：Hook Lab + Experience Log

這版把 Virtual Audience 的輸出契約收緊：不再輸出「AI 假裝讀者的內心戲」，改成可審計的 Experience Trace。

新增規則：

- Virtual Audience Preflight 必須在可行時先跑 Hook Lab，比較 3-5 個 hook 的停留壓力、冷啟動清晰度、歷史類比與主要阻塞點。
- 只有前 1-2 個 hook 進入 full-post Experience Log，避免把成本燒在低品質變體上。
- Experience Log 必須列出 variant、persona / agent lens、evidence trace、read path、likely action、share blocker、confidence。
- 禁止輸出 chain-of-thought、讀者內心獨白、或未經要求的假留言。
- 可以預測 comment types，例如 `teach_me` / `skepticism`，但不能寫成「讀者可能留言：……」。
- `/predict` 若保存 `virtual_audience_snapshot`，只保存 Hook Lab winner 與 Experience Log summary，不保存隱藏推理。
- `/review` 可回測 Hook Lab winner 和 Experience Log 的 likely action 是否命中。

版本：

- Main `SKILL.md`：`2.2.1`
- `analyze` / `predict` / `review`：`2.2.1`
- Runtime budget policy：`2.2.1`
- Compiled memory schema：`2.2.1`
- Eval rubric：`2.2.1`

---

## 2026-05-15 - Audience Intelligence Merge：Reader Panel + Virtual Audience 2.0

這版把 repo 端的 OranSim 2.1.0 架構，和 installed 端新增的 Virtual Audience 2.0 合併成同一套 Audience Intelligence。

核心合併原則：

- Reader Panel 負責讀者層診斷：誰會讀、哪裡流失、會不會留言 / 收藏 / 分享。
- Virtual Audience Preflight 負責發文前壓力測試：Stop / Depth / Discourse / Spread，以及 Fatigue / AI Slop 風險。
- `compiled/reader_personas.*` 是 evidence；12 個 Virtual Audience agents 只是 interpretation lenses。
- 所有 audience simulation 都必須先過 `knowledge/_shared/audience-intelligence.md` 的 evidence gate。
- What-If 仍然只能叫歷史類比推算，Virtual Audience 可以選改法，但不能宣稱 causal lift 或保證提升。
- `/predict` 可在使用者確認 persistence 時保存 `virtual_audience_snapshot`，供 `/review` 發文後回測校準。

版本：

- Main `SKILL.md`：`2.2.0`
- `analyze` / `predict` / `review`：`2.2.0`
- Runtime budget policy：`2.2.0`
- Compiled memory schema：`2.2.0`
- Eval rubric：`2.2.0`
- FAILSAFE：`1.2.0`

---

## 2026-05-12 - OranSim 蒸餾架構：Reader Panel、What-If、Momentum、Audit Tag

這版把 OranSim 裡最值得借的決策結構蒸餾進 AK體，但不照搬大型因果模擬器。重點是讓 AK體從「檢查貼文」往「模擬讀者反應、比較改法、說清楚可信度」前進。

### Reader Panel MVP

- 新增 `scripts/build_reader_personas.py`，從 tracker 的留言、回覆與分享/轉發 proxy 萃取 3-5 個 reader personas。
- `scripts/build_compiled_memory.py` 現在會一起產生 `compiled/reader_personas.json` 和 `compiled/reader_personas.md`。
- `/analyze` 新增 Reader Panel Step 4.5，但它受 runtime、config、evidence gate 控制：lite 關閉、standard 詢問、deep 可啟用。
- 新增 `threads_reader_panel.log` 的 append-only cache 規則。模擬結果、cache hit、skip、error 都必須有 schema、reason 與狀態。
- Reader personas 明確不寫進 `brand_voice.md`，避免把讀者模擬污染成寫作聲音規則。

### What-If Projection

- `/analyze` 新增 What-If Projection 規格，只能做「歷史類比推算 / comparison-set shifting」。
- 禁止使用 causal lift、保證提升等語言。
- 比較集不足時只給方向，不輸出假精準數字。

### Momentum + Quantile Prediction

- `compiled/account_state.md` 新增 momentum score，範圍固定在 `[-0.30, +0.30]`。
- `/predict` 從舊的主觀 conservative/baseline/optimistic 語言，改成 quantile-first：
  - comparable >= 8：P25 / P50 / P75
  - comparable 5-7：min / median / max
  - comparable < 5：降級成方向性判斷
- `prediction_snapshot` 規格新增 method、sample_size、bandwidth_pct、momentum_factor、approximation_mode。

### Degradation Gate + Audit Tag

- `knowledge/data-confidence.md` 新增 Behavior Gates，信心等級會改變輸出形狀，不只是加一句 caveat。
- `/analyze`、`/predict`、`/draft`、`/topics`、`/voice` 都開始引用降級行為。
- `/analyze` 與 `/predict` 規格新增 Audit Tag：深度、資料路徑、比較集、降級、近似方式、cache hit、Reader Panel 狀態。

### Sub-skill Registry

- 新增 `skills/registry.yaml`，集中記錄 sub-skill path、trigger、capability、required data、degradation tier。
- `SKILL.md` 與 `AGENTS.md` 保留原路由表作為低 token fallback，但要求與 registry 語意保持一致。

### 版本

- Main `SKILL.md`：`2.1.0`
- Changed sub-skills：`analyze/draft/predict/topics/voice 2.1.0`
- Runtime budget policy：`2.1.0`
- Compiled memory schema：`2.1.0`
- Eval rubric：`2.1.0`
- FAILSAFE：`1.1.0`

---

## 2026-05-07 - AK-Threads-Booster 2.0 正式版

AK體 2.0 把系統從「Threads 發文 skill」升級成更完整的個人內容決策作業系統：低 token compiled memory、Next Move Engine、本地面板、Voice Fingerprint、`/draft` 作戰包、安全 `/update`，以及全 agent 通用安裝入口都放進正式版。

這版的重點不是把輸出變長，而是讓日常使用更省 token、更穩、更像用戶本人，也更容易交給任何支援 repo instructions / skill directory 的 agent 使用。

### 全 agent 通用入口

- `AGENTS.md` 是低 token agent router。
- `SKILL.md` 保留給會讀 skill metadata 的 agent。
- 移除特定 agent 平台專屬的 plugin metadata 與安裝說明。
- GitHub / GitLab README 會分別使用對應平台的安裝 URL。

### `/voice` 升級成創作基因蒸餾

`/voice` 從「讀完整 tracker 後直接分析文風」升級成兩段式蒸餾：本地腳本先做確定性統計，AI 再負責認知層、張力、禁區與 `/draft` 可用化。目的不是產出更長的 Brand Voice，而是讓 `/draft` 更像用戶本人會想、會切、會寫。

### 新增 `/update`：安全檢查新版與選擇性自動更新

AK體新增 `/update` 模組，可以檢查 GitHub 上的 AK-Threads-Booster 是否有新版，也可以在用戶明確同意後安裝每週自動檢查更新。

更新邏輯走 `scripts/check_skill_update.py`：

- 只允許 clean repo 的 fast-forward 更新。
- 如果有本地修改、未追蹤檔案、local-only commits 或衝突，會停下回報。
- 不會自動 reset、rebase、stash 或覆蓋本地檔案。
- 每次檢查或更新後，會主動問用戶要不要開啟每週自動檢查，但不會預設開啟。
- 即使用戶沒有主動輸入 `/update`，在第一次 `/setup`、安裝說明或 skill 維護情境中，AK體也會主動告知這個選項並詢問是否開啟。

### 新增 Voice Fingerprint

新增 `scripts/build_voice_distillation.py`，會從 `threads_daily_tracker.json` 產生：

- `compiled/voice_fingerprint.md`
- `compiled/voice_fingerprint.json`

它會先算出高互動貼文、開頭 / 結尾模式、段落節奏、常用轉折詞、標點、英文混用、留言回覆語氣、候選信念句、反 voice 候選與校準錨點。這些是 runtime cache，不取代 tracker。

`scripts/build_compiled_memory.py` 現在也會一起重建 voice fingerprint，所以更新 compiled memory 時不會漏掉 `/voice` 的新底稿。

### `/voice` 新增認知層

`/voice` 現在會把分析從 14 維擴成 15 維，新增：

- 核心信念
- 判斷框架
- 觀點張力
- 信念邊界

每個重要結論都要標注它是高互動 pattern、近期穩定 pattern、歷史 pattern，還是薄弱證據。這可以避免把很久以前的寫法硬塞進現在的 `/draft`。

### Brand Voice 變成 `/draft` 可執行作戰包

`brand_voice.md` 模板新增：

- `Cognitive Core`
- `Voice Fingerprint`
- `Anti-Voice / Forbidden Zone`
- `/draft Quick-Reference Pack`
- `Calibration Pairs`

這些 section 讓 `/draft` 不只是模仿句型，而是先對齊用戶的立場、判斷方式、開頭/結尾習慣，以及哪些寫法一碰就不像本人。

### `/draft` 讀取優先級更新

`/draft` 現在會優先讀：

1. Manual Refinements
2. Cognitive Core
3. `/draft Quick-Reference Pack`
4. Anti-Voice / Forbidden Zone
5. Voice Fingerprint

如果舊版 `brand_voice.md` 還沒有這些 section，`/draft` 會提醒重新跑 `/voice`，而不是假裝 voice baseline 已經夠精準。

### 版本

- Main `SKILL.md`：`2.0.0`
- 全部 sub-skill：`2.0.0`
- Runtime budget policy：`2.0.0`
- Compiled memory schema：`2.0.0`

---

## 2026-04-26 - 新增本地視覺面板：把帳號狀態變成可以看的儀表板

AK體多了一個本地視覺面板。你不需要再打開 tracker JSON、也不用翻 markdown 檔，就能在一頁看到帳號全貌、最近趨勢、最強主題、留言訊號跟 compiled memory。面板本身完全本地、零 token — 看數據不花用量，AI 動作要按下按鈕才觸發。

### 為什麼會想要這個面板

- **寫貼文前先掃一眼，比直接叫 `/analyze` 省 token**。30 秒掃完帳號狀態，再決定要不要花 token 進 AI 流程。
- **不用切到 IDE 就能看 compiled memory**。下一步行列、帳號診斷直接呈現在畫面上。
- **Demo 給合作對象看更直覺**。不需要解釋 tracker JSON 是什麼，直接秀畫面。
- **非技術用戶也能用**。匯入 tracker JSON 就跑，不需要 Python，不需要懂指令列。

### 一頁看完整個帳號

- **帳號總覽**：貼文數、總觀看、互動率三張指標卡，每張都帶「過去 14 天 vs 再前 14 天」的趨勢晶片，紅綠箭頭一眼看出最近狀態走升還是走跌。
- **觀看曲線 + 中位數基準線**：最近 14 天的觀看曲線會疊一條虛線基準，落在線上是「比平常好」、線下是「比平常差」，不需要心算。
- **重點窗口**：最佳貼文、最強主題、最近一篇拉到最上面，不用往下捲。
- **下一步行列 + 帳號訊號**：自動讀取 compiled memory，演算法 / 心理 / 反 AI 三軸診斷直接顯示。
- **可讀檔案**：歷史貼文（按時間 / 按主題）、留言記錄全部 markdown 排版渲染，標題、清單、粗體都正確呈現，不再是 raw text。
- **貼文檢視**：可以搜尋、按主題 / 類型 / 時間過濾，點任一篇就能看完整內文跟所有指標。

### 啟動方式

```
python scripts/panel_server.py --open
```

會自動找 tracker、companion 檔、compiled memory。如果資料在另一個資料夾，加 `--data-root <path>`。沒有 Python 也能直接用瀏覽器打開 `panel/index.html`，匯入 tracker JSON 即可。

也可以在 Skill 裡用 `/panel` 觸發。

### 零 token 預設

面板本身不會發出任何 AI 請求：

- 圖表、排序、過濾、搜尋都在瀏覽器本地計算。
- **分析 / 預測 / 檢查** 三顆按鈕會把選中的貼文打包成 prompt，放在面板下方的文字框，要送出時才複製給 AI。
- **重建 compiled memory** 在本地執行 `scripts/build_compiled_memory.py`，產生新的低 token 記憶檔，下次叫 Skill 直接用。

### 介面設計

- **編輯級配色**：單一 indigo 強調色 + 中性紙白底，沒有粉彩漸層或裝飾色塊。
- **Light / Dark 自動切換**：跟著作業系統設定走，不需要手動。
- **中英雙語**：一鍵切換，整個面板（含 i18n label）都會跟著翻譯。
- **真 SVG 圖示**：topbar 五顆按鈕（語言、資料夾、Tracker、範例、重建）改用 inline SVG，沒有外部依賴、沒有字型 CDN。
- **Markdown 渲染**：compiled memory 跟 companion 檔內的 H1~H4、有序/無序清單、粗體、斜體、行內程式碼、程式區塊全部正確排版。
- **資料密度優化**：1440px 寬之下，hero → 重點窗口 → command center 變成清楚的「概覽 → 重點 → 操作」垂直節奏。

### 新增檔案

- `panel/`：靜態 HTML / CSS / JS，零外部依賴。
- `scripts/panel_server.py`：dependency-free 本地 server，可選 `--data-root` / `--open`。
- `skills/panel/SKILL.md`：`/panel` 指令模組。

---

## 2026-04-25 - AK體架構加固：更省 token、更穩、更會判斷下一篇

這次更新把 AK體從「會分析與寫文」升級成更完整的 Threads 經營判斷系統。核心改進是：日常使用更省 token，判斷更一致，下一篇內容不再從零猜，而是根據帳號狀態、演算法訊號、受眾心理與反 AI 風格一起判斷。

### 更省 token 的日常模式

AK體現在會把歷史資料整理成低 token 記憶檔，日常分析不需要每次重讀完整 tracker 和大型知識庫。

新增與強化的低 token 檔案包括：

- `compiled/account_wiki.md`：帳號基本狀態與歷史摘要。
- `compiled/account_state.md`：三軸帳號診斷。
- `compiled/personal_signal_memory.md`：這個帳號自己的演算法、心理、反 AI 訊號記憶。
- `compiled/next_move_queue.md`：下一篇可以考慮的方向。
- `compiled/post_feature_index.jsonl`、`cluster_wiki.json`、`recent_window.md`：用來快速比對歷史貼文、題材重複與近期狀態。

使用上會更快，也比較不容易因為一次分析就消耗大量 Agent 用量。

### 新增低 token / 高 token 選擇

當設定還沒固定時，Skill 會先問用戶這次要用哪種模式：

- **低 token 版**：比較快、省用量，適合日常檢查、一般選題、普通草稿。
- **高 token 版**：讀得更深，適合重要貼文、微妙風格判斷、演算法邊界問題，但比較慢也比較花用量。

用戶可以把偏好設成固定模式，也可以之後再改。

### 新增三軸帳號診斷

AK體現在會把帳號狀態拆成三個面向：

- **演算法狀態**：最近觸及、留言率、分享率、題材重複、紅線風險。
- **受眾心理狀態**：現在更需要信任、共鳴、具體經驗、可轉述觀點，還是高品質討論。
- **反 AI 狀態**：內容是否太完整、太工整、太像整理文，缺少人的判斷、限制感與現場感。

這些判斷都仍然以 `threads_daily_tracker.json` 為準。低 token 檔案只是整理後的快取，不會取代原始資料。

### 新增 Next Move Engine

AK體不再只問「下一篇要寫什麼」，而是先判斷「下一篇最該補哪個成長瓶頸」。

可能的方向包括：

- **補人格判斷**：資訊量夠，但人的立場、經驗、取捨不夠明顯。
- **澄清分歧**：需要提高討論密度，但避免變成吵架或釣留言。
- **擴散型實用觀點**：需要讓非粉也能一眼理解、收藏或轉發。

每個方向都必須先通過 AK體內建演算法規則：避開紅線，再確認要強化哪個正向訊號，最後才用心理學與反 AI 檢查調整表達方式。

這不是公式庫，也不是爆文模板。它的用途是讓用戶更清楚知道：下一篇為什麼該這樣寫。

### 演算法紅線更一致

`/analyze` 和 `/draft` 現在共用同一份紅線規則，不再各自維護一套判斷。

這代表同一段內容在分析與草稿階段，應該會得到一致的紅線判斷，例如：

- 互動誘導
- 標題黨
- 開頭與內文不一致
- 低原創性
- 連續同題材
- 低品質外部連結
- AI 內容標示與人格感問題

如果踩到明確紅線，AK體會直接提醒，因為這類問題可能影響分發。

### 輸出更像顧問，不像報告機

面向用戶的輸出會更精簡、更決策導向：

- 日常 `/analyze` 預設用 brief mode，只輸出真正重要的風險、機會與具體修改點。
- 不主動整篇重寫用戶已經寫好的貼文，只給「哪裡、為什麼、怎麼改」。
- 輸出會跟隨用戶使用的語言。用戶用中文，就少用不必要的英文術語；用戶用英文，就可以正常使用英文專業術語。`S2`、`R5` 這類 AK體內部代號第一次出現時仍會解釋。

### 更安全的資料更新

會寫入 tracker、style guide、concept library 或設定檔的流程，現在統一走備份與安全寫入規則：

- 寫入前先備份。
- 使用暫存檔再替換，降低寫壞檔案風險。
- 舊備份會自動控制數量。
- compiled memory 是快取，可以重建，不會當成唯一資料來源。

### 新增自我優化閉環

AK體現在可以把使用過程中確認的錯誤或漏判記錄下來，再透過 `/optimize` 轉成後續規則更新。

這個流程不會自動亂改。只有當用戶明確指出「這次判斷錯了」或「這裡漏掉了」，才會進入學習記錄。

### 新增維護與測試基準

新增 `evals/` 測試規則，讓後續維護可以檢查：

- `/analyze` 不應主動整篇改寫。
- `/draft` 不能跳過 freshness gate。
- 紅線判斷要一致。
- 寫入流程要有備份。
- Next Move 不能退化成公式庫。
- 用戶輸出要跟隨用戶語言；中文情境不堆英文術語，英文情境保留專業英文表達。

### 版本

- Main `SKILL.md`：`1.2.2`
- `setup`：`1.2.1`
- `analyze` / `draft` / `review`：`1.2.2`
- `topics` / `predict`：`1.1.2`
- Runtime budget policy：`1.1.0`
- Eval rubric：`1.2.2`

---

## 2026-04-22 - 第一版優化：寫稿前先對齊，品牌聲音不再當成死規則

這一版的重點，是讓 AK體不要太快直接產稿，而是先跟用戶對齊角度、事實與語氣。它讓寫稿流程更像合作，不像按一下就吐出一篇。

### `/draft` 寫稿前會先討論

研究與查證完成後，AK體不會直接開寫，而是會先問幾個跟這篇內容有關的問題，例如：

- 這個角度要不要採用？
- 這個說法是否有你的第一手經驗？
- 有沒有需要先避開的爭議或留言區反駁？
- 這篇要走更保守，還是更有立場？

這讓草稿比較不容易偏題，也比較不容易把用戶沒說過的事寫成確定事實。

### 討論模式可以開關

用戶可以決定 `/draft` 要不要每次都跟自己討論：

- **只這次**：這次討論，下次再問。
- **always on**：以後都先討論。
- **always off**：以後直接產稿，適合想要快一點的流程。

設定會存在 `threads_booster_config.json`，之後可以再改。

### 個人事實以用戶自己的內容為準

如果草稿涉及用戶自己的經歷、事件順序、做過的事，AK體會以用戶自己的貼文與手動補充為準。網路搜尋不能推翻用戶自己的歷史內容。

查不到或不確定的個人細節，會標成 `[confirm with user]`，不會自己猜。

### `/voice` 變成可修正的聲音初稿

`/voice` 產出的品牌聲音不再被當成不可更動的定稿，而是「可校正的初稿」。

新增重點：

- 會更細地分析用詞、開頭、收尾、標點、節奏、中英夾雜與論證習慣。
- 新增 `Manual Refinements` 區塊，讓用戶自己補「這裡不準」、「我不會這樣講」、「這句很像我」。
- 之後重跑 `/voice` 時，會保留用戶手動修改，不會直接覆蓋。

這讓 Brand Voice 更接近用戶自己認可的聲音，而不是 AI 單方面整理出來的印象。

### `/analyze` 和 `/review` 也能追問

分析或檢討完成後，AK體可以補問幾個針對該篇內容的問題，幫用戶決定要不要深入調整。這跟 `/draft` 使用同一組討論偏好。

### `/review` 會回看當初的寫稿決策

如果一篇文先經過 `/draft` 討論，後續 `/review` 可以回頭看當初採用或放棄了哪些角度，再對照實際表現。這讓每一次發文不只是單次結果，而是能累積成下次判斷的依據。

### 新增檔案

- `threads_booster_config.json`：保存討論模式、runtime 偏好等設定。
- `CHANGELOG.md`：記錄 AK體的產品更新。

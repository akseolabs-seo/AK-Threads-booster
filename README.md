[中文](README.md) | [English](README.en.md)

# AK體 3.1 - Threads 創作決策 skill

AK-Threads-Booster 是這個 skill 的內部代號與安裝 id。

這是一套給 Threads 創作者用的 AI skill（技能包）。它用你自己的發文紀錄，幫你選題、起草、檢查、預測和復盤。它不保證爆文，做的是讓每一次發文的決定都有你自己的資料可以對照。

3.0 是一次大改版：技能層重寫、聲音模型換成全新做法、新增一個本機面板。3.1 在這個基礎上加了兩件事：聲音 2.0（讓草稿更像你的結構與想法），以及回歸的虛擬群眾（`/audience`，發文前模擬不同讀者的反應）。知識庫的內容（演算法、心理學、AI 味檢測、紅線）原樣保留。

---

## 每天怎麼用

一句「今天發什麼」（`/today`）就會跑完這個流程：

1. 檢查資料新不新。超過 24 小時沒更新，會先問你要不要跑 `/refresh`。
2. 看昨天那篇和你自己的基準線（前 30 篇的瀏覽數中位數，並標出樣本數）差多少。
3. 列出 3 個值得寫的題目：先放你在靈感清單存的，再補 `/topics` 找到的。
4. 你選一個，交給 `/draft` 起草，再用 `/analyze` 檢查你改過的版本。
5. 發完之後用 `/review` 或 `/refresh` 把結果收回來，聲音模型會拿你實際發出去的版本和草稿比對，學你的修改。

其他模組也可以單獨使用：

| 模組 | 做什麼 |
|---|---|
| `/setup` | 第一次使用：匯入歷史貼文，產生風格指南和概念庫 |
| `/refresh` | 更新資料：有 Threads API token 就走 API，沒有就用已登入的瀏覽器讀你自己的個人頁 |
| `/voice` | 建立聲音模型：留存貼文、中性改寫、改寫規則、「我怎麼想」、聲音摘要、「我不會這樣寫」清單、盲測評審 |
| `/topics` | 從留言和歷史資料找下一個題目，存進靈感清單 |
| `/draft` | 兩段式起草：先寫立場與結構計畫，再照你真實發過的貼文與改寫規則寫；過演算法紅線，再用腳本檢查 |
| `/analyze` | 針對你已經寫好的貼文給診斷（不重寫你的文字）：紅線、確定性檢查、語感偏離、AI 味 |
| `/audience` | 虛擬群眾：用你真實的讀者留言建立讀者角色，發文前模擬誰會停、誰會讀完、誰會留言、誰會收藏轉發；發文後拿實際結果對照 |
| `/predict` | 用你的歷史資料估計 24 小時表現，只給區間 |
| `/review` | 發文後對照預測和實際，更新 tracker（資料檔），學習你的修改 |
| `/panel` | 開啟本機面板 |
| `/update`、`/optimize` | 檢查更新；把記錄下來的誤判整理成規則修改建議 |

---

## 聲音模型：怎麼運作，以及它做不到什麼

舊版會產生一份很長的「品牌聲音描述」，再要 AI 照描述寫。3.0 改成三個分工：

- **你真實發過的貼文是生成的依據。** 起草時，系統依題目、格式、長度從你的歷史貼文挑出最相關的幾篇完整原文，AI 照那些原文的寫法寫。
- **腳本是檢查器。** 起草後由腳本比對版面、句子節奏、標點、句尾習慣、你的禁用清單，以及你從沒用過的 AI 慣用語，標出具體的句子。AI 只修被標出來的地方，最多兩輪，而且不能因此踩回演算法紅線。
- **你的修改是老師。** 你把草稿改成實際發出去的版本，`voice.py learn` 會比對差異，記到 `voice_edits.jsonl`，下一次起草就會參考。

誠實的說明：這個做法的目的是減少你的修改量，不是複製任何人。檢查器能不能分辨「你」和「不是你」，每個帳號不一樣，要用 `python scripts/voice.py eval` 在你自己的資料上量。貼文少於 5 篇時檢查器不給判斷，少於 20 篇時只是粗略參考。3.0 的兩篇盲測重建已由 3.1 的留存貼文與盲測評審取代（見下節）。

`brand_voice.md` 是一份短檔案：`## 我的補充`、`## 我不會這樣寫` 只有你會改；`## 學到的偏好`、`## 改寫規則`、`## 我怎麼想` 由系統維護（在標記之間），你的補充永遠優先、永遠不會被覆寫。

---

## 3.1 聲音 2.0：多了什麼，量到什麼，推論什麼

3.0 的盲測發現，草稿學得到段落空行，卻退回平淡的書面語：丟掉了你的開頭手法、獨立成行的短句、編號清單和口語用字。聲音 2.0 針對這點加了四個東西：

- **中性改寫配對（neutral pairs）。** 每篇貼文由 agent 寫一份「同樣內容、去掉個人風格」的平淡版，存在 `voice_pairs.jsonl`。引擎拿你的原文和平淡版對照，才看得出什麼是你特有的。起草時封包會附上「平淡版 → 原文」，讓模型看到轉換方式，不只看到目標。這份資料是 agent 付出成本產生的，所以當作使用者資料保存，不當快取。
- **結構動作（moves）。** 腳本用固定的偵測規則數出你的開頭類型、先問再答、獨立短句、編號清單、刪節號、收尾方式等，附基礎比例。起草時照最接近的範例骨架走，檢查時指出缺了哪個計畫中的動作。偵測規則不含任何個人用語。
- **改寫規則與「我怎麼想」（rules 與 mind）。** 從配對歸納出最多 12 條你把平淡句改成你的句子的規則；另外記下你反覆出現的信念、判斷框架、並存的兩種立場、不會說的話、常反駁的對象。每一條都要附貼文編號與逐字引文，腳本驗證引文真的在那篇貼文裡才會存入；只在一篇出現的標為暫定。「我怎麼想」只決定立場，不會蓋過事實或你指定的角度；你在 `## 我的補充` 的修正優先。
- **留存貼文與盲測評審。** `voice.py holdout init` 先固定留下約兩成貼文，之後所有學習步驟都看不到它們。評審先要通過驗證（能在你的真實貼文和它的中性改寫之間挑對），驗證接近亂猜時，系統不會報告它對草稿的判斷。評審最好是另一個 agent 或另一個模型；若是同一個模型，報告會明說。

量測與推論的分界：數得出來的是結構動作比例、用字相對平淡版的差異、檢查器對「明顯不像」的辨識；是推論的是規則與信念的歸納（由 agent 寫、腳本只驗證引文存在）和評審的判斷。`voice.py eval` 只是「明顯不像」的偵測器，不是「像你」的證明。以上都不保證草稿能以假亂真。

## 3.1 虛擬群眾：回歸，但換了做法

虛擬群眾不問「大家會不會喜歡」，問的是：誰會停下來、誰會讀完、誰會留言、誰會收藏或轉發，以及留言區會變成什麼樣子。

2.x 的版本是由寫稿的同一個模型扮演讀者、再替自己打分，結果過於友善而且沒有校準。3.1 保留概念、拿掉那些問題：

- **讀者角色來自真實留言。** `/audience` 先把你的讀者留言逐則標記功能（求教、認同、質疑、反例、接梗、補充案例、想私訊等），再依證據歸納出 6 到 12 位讀者；沒有留言證據的特徵一律標為「推測」，並且永遠有「陌生人」與「安靜收藏者」兩位推測型讀者。你可以新增或修改讀者（標為使用者）。
- **留言語料要乾淨。** 只取別人說的話；你自己的回覆不算（`comments[]` 的 `user` 要是讀者的帳號，你的回覆放 `my_replies[]`）。`/refresh` 現在會記錄每則讀者留言的帳號與內容。
- **獨立執行。** 模擬在沒看過寫稿對話的獨立 context（可用時為 subagent）裡進行；做不到時輸出會註明「同一 context」並把信心降一級。
- **強制結構。** 每位讀者要先只看開頭決定停不停，再看內文；每位讀者都要說出一個具體負面，或說明為何棄權；腳本會依證據設上限，全員叫好的結果會被退回。輸出是低／中／高的層級，不是漂亮的分數。
- **基準線永遠在旁邊。** 最像的歷史貼文給出一個不經過 agent 的判斷，與 agent 的判斷並列。每次執行都會存檔，發文後拿實際結果對照（`audience.py review`）；還有逐篇留一法回測（`audience.py loo`）告訴你 agent 有沒有贏過基準線，沒贏就直接說沒贏。

誠實說明：這是模擬。能量測的是歷史相似貼文的表現、留言功能分布和互動形狀；屬於推論的是各位讀者「會怎麼反應」。引用的留言只會是你真實收過的留言，絕不會是編的。結果不是爆文保證，一篇貼文也不會改變讀者權重。

---

## 資料怎麼進來

兩條路，行為跟 2.x 相同：

- **Threads API**：有 token 時優先使用，較快、較穩，也適合排程。`/setup` 和 `/refresh` 會帶你完成。
- **已登入的瀏覽器**：沒有 API 時，agent 用你已登入的瀏覽器讀你自己的個人頁，速度較慢、較容易受版面改版影響。

另外還可以用 Meta 帳號資料匯出（JSON 較佳）或直接貼上你已有的資料。讀者留言要連同留言者帳號一起記錄；你自己的回覆另放 `my_replies[]`，這樣虛擬群眾才不會把你自己的話當成讀者的話。3.0 特別要求保留貼文裡的換行，因為聲音模型要從版面學習；重新執行 `/refresh` 時，會把先前被壓成一行的貼文還原。

---

## 本機面板與連接 agent

```bash
python scripts/panel_server.py --data-root "<你的工作資料夾>" --open
```

面板有七個畫面：今天、寫作、靈感、內容庫、洞察、聲音、設定。它只在本機（loopback）運作，不會替你發文；它規劃發文佇列、讓你複製文字，由你自己貼到 Threads。

面板可以呼叫你電腦上已安裝的 agent 命令列工具（Claude、Codex、Pi、Grok、Gemini，或自己填的指令），做起草、分析等動作。預設的設定中，尚未依官方文件確認參數的會標示「未驗證」。

聊天裡的技能和面板共用同一份 `threads_workspace.json`（靈感、草稿、佇列），所以兩邊看到的是同一份內容。

---

## 安裝

把這個 repo 給你的 agent：

```text
https://github.com/akseolabs-seo/AK-Threads-booster
```

支援 skill 或 repo instructions 的 agent 可以讀 `AGENTS.md` 或 `SKILL.md`，再依指令進入各模組。支援 OpenAI/Codex 式探索的環境也可以讀 `agents/openai.yaml`。手動安裝：

```bash
git clone https://github.com/akseolabs-seo/AK-Threads-booster.git
```

再把 repo 放到你的工具對應的 skill 目錄。需要 Python 3.9 以上；API 路徑需要 `requests`。聲音引擎和面板只用標準函式庫。

安裝後用 `/update` 檢查新版。它會問你要不要開啟每週自動檢查；只有本地 repo 乾淨且能 fast-forward 時才會更新，有本地修改就停下回報，不會覆蓋。

---

## 3.0 移除了什麼

- 低 token／高 token 的選擇問題。深度現在自動決定：預設用精簡卡片加針對性讀取，重要貼文、你要求完整說明、或紅線判斷有歧義時才讀完整知識。設定檔的 `runtime.depth` 仍可強制指定，舊的 `token_mode` 會被忽略。
- 舊的聲音蒸餾流程：`build_voice_distillation.py`、`evaluate_voice_fidelity.py`、15 個維度的描述、約 28 段的 `brand_voice.md`、`voice_fingerprint.*`、`voice_runtime_pack.*`、`exemplar_bank.md`、`exemplar_index.jsonl`。
- Firehose／題材雷達，以及 2.x 那套由同一個模型扮演讀者並自評的「虛擬觀眾」。3.1 以上面說明的新做法重新加入，`scripts/build_reader_personas.py` 與 `compiled/reader_personas.*` 已由虛擬群眾引擎取代（快取改為 `compiled/audience_summary.json`）。
- `ORANSIM_DISTILLATION_PLAN.md` 與 `docs/FREE-SIGNAL-SOURCES.md`。

## 從 3.0 升級到 3.1

- 新增的使用者檔案：`voice_holdout.json`、`voice_pairs.jsonl`、`voice_rules.json`、`voice_mind.json`、`audience_labels.jsonl`、`audience_agents.json`、`audience_runs.jsonl`。執行 `/voice` 會依序建立前四個，`/audience` 建立後三個。
- 已建好的聲音模型重新跑一次 `/voice`：先 `holdout init`，再寫中性改寫。留存貼文會從語料中移出，所以聲音摘要的篇數會減少。
- 如果 tracker 的 `comments[]` 把你自己的回覆存成沒有帳號的留言，虛擬群眾會把它們排除並回報數量；請跑一次 `/refresh` 讓讀者留言帶帳號。

## 從 2.x 升級

- 你的 tracker 和 `brand_voice.md` 都保留。第一次執行 `python scripts/voice.py build`（或 `/voice`）時，舊的 `brand_voice.md` 會先備份，再縮成三個區塊，原本的 `## Manual Refinements (user-edited)` 會原文搬進 `## 我的補充`。
- `compiled/` 裡舊的 `voice_*`、`exemplar_*` 檔案不再使用，可以刪除；執行 `python scripts/build_compiled_memory.py --tracker threads_daily_tracker.json` 會重建。
- `voice_corrections.jsonl` 仍會被讀取（視為舊來源的修改紀錄），但不會再寫入。
- 新增 `threads_workspace.json`；`/setup` 或 `/topics` 第一次需要時會從 `templates/workspace-template.json` 建立。
- 舊的面板狀態（`.ak-panel/`）在欄位仍存在時會被讀取。

---

## 最適合誰

- 持續經營 Threads、有一定發文量，想用自己的資料做決定的創作者
- 想讓草稿更像自己、減少改稿時間的人
- 想把「選題、發文、復盤」固定成每天流程的人

資料很少時，系統會直接說明可信度有限（資料可信度分級見 `knowledge/data-confidence.md`），並降低結論的強度。

## 目錄結構

```text
AK-Threads-booster/
|- SKILL.md, AGENTS.md            路由入口
|- agents/openai.yaml
|- skills/<名稱>/SKILL.md          today、setup、refresh、voice、topics、draft、analyze、audience、predict、review、panel、update、optimize
|- skills/registry.yaml
|- knowledge/                     演算法、心理學、AI 味檢測、紅線、卡片、INDEX.md（決策對應來源）
|- scripts/                       voice.py 與 voice_engine/、audience.py 與 audience_engine/、post_checks.py、panel_server.py、fetch_threads.py、parse_export.py、build_compiled_memory.py 等
|- panel/                         本機面板前端
|- templates/                     tracker、風格指南、工作區、FAILSAFE 寫入政策
|- evals/  examples/  docs/
```

---

## Star History

<a href="https://www.star-history.com/?repos=akseolabs-seo%2FAK-Threads-booster&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&legend=top-left" />
 </picture>
</a>

---

## License

MIT License. See [LICENSE](./LICENSE).

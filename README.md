[中文](README.md) | [English](README.en.md)

# AK體 3.0 - Threads 創作決策 skill

AK-Threads-Booster 是這個 skill 的內部代號與安裝 id。

這是一套給 Threads 創作者用的 AI skill（技能包）。它用你自己的發文紀錄，幫你選題、起草、檢查、預測和復盤。它不保證爆文，做的是讓每一次發文的決定都有你自己的資料可以對照。

3.0 是一次大改版：技能層重寫、聲音模型換成全新做法、新增一個本機面板，知識庫的內容（演算法、心理學、AI 味檢測、紅線）原樣保留。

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
| `/voice` | 建立聲音模型、看聲音摘要、維護「我不會這樣寫」清單、測量檢查器的準確度 |
| `/topics` | 從留言和歷史資料找下一個題目，存進靈感清單 |
| `/draft` | 依題目起草，照你真實發過的貼文來寫，過演算法紅線，再用腳本檢查像不像你 |
| `/analyze` | 針對你已經寫好的貼文給診斷（不重寫你的文字）；也能做發文前的受眾證據判斷 |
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

誠實的說明：這個做法的目的是減少你的修改量，不是複製任何人。檢查器能不能分辨「你」和「不是你」，每個帳號不一樣，要用 `python scripts/voice.py eval` 在你自己的資料上量。貼文少於 5 篇時檢查器不給判斷，少於 20 篇時只是粗略參考。盲測重建（拿兩篇沒讓模型看過的貼文重寫）只有兩個樣本，只能當感覺的參考。

`brand_voice.md` 變成只有三個區塊的短檔案：`## 我的補充`、`## 我不會這樣寫`、`## 學到的偏好`。前兩個只有你會改，第三個由系統維護。

---

## 資料怎麼進來

兩條路，行為跟 2.x 相同：

- **Threads API**：有 token 時優先使用，較快、較穩，也適合排程。`/setup` 和 `/refresh` 會帶你完成。
- **已登入的瀏覽器**：沒有 API 時，agent 用你已登入的瀏覽器讀你自己的個人頁，速度較慢、較容易受版面改版影響。

另外還可以用 Meta 帳號資料匯出（JSON 較佳）或直接貼上你已有的資料。3.0 特別要求保留貼文裡的換行，因為聲音模型要從版面學習；重新執行 `/refresh` 時，會把先前被壓成一行的貼文還原。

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
- Firehose／題材雷達，以及「虛擬觀眾」模擬的殘留文字。`/analyze` 的受眾證據層（用你自己的歷史貼文和真實留言型態分佈判斷）保留。
- `ORANSIM_DISTILLATION_PLAN.md` 與 `docs/FREE-SIGNAL-SOURCES.md`。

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
|- skills/<名稱>/SKILL.md          today、setup、refresh、voice、topics、draft、analyze、predict、review、panel、update、optimize
|- skills/registry.yaml
|- knowledge/                     演算法、心理學、AI 味檢測、紅線、卡片、INDEX.md（決策對應來源）
|- scripts/                       voice.py 與 voice_engine/、post_checks.py、panel_server.py、fetch_threads.py、parse_export.py、build_compiled_memory.py 等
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

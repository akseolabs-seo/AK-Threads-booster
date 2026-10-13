# Pre-publish output (`/audience` mode run)

In the user's language, decision first. Tiers are `low`, `mid`, `high` (low / 中 / 高), never /10 scores. Every simulated reaction is marked 模擬. Skip a block only when its data does not exist and say why.

```text
## 虛擬群眾（模擬，不是真實讀者，不保證結果）

### 一句話結論
[真爆文候選 / 中高機率 / 安全文 / 暫時不要發]  信心：[Weak / Directional / Usable / Strong]
基準線（只看最像的歷史貼文，不經過 agents）：[tier]，n=[N]，相對瀏覽中位數 [x]
agents 的判斷：[verdict]。兩者不一致時，以基準線為準並說明原因。

### Hook 關卡（只看前 1-3 句，先於內文）
- 前 1-3 句原文：
- payoff 出現在第幾句：
- 最大 friction：
- 開頭值不值得保留：
| Agent | 停下來嗎 | 原因（模擬） | friction |

### 歷史相似
| 歷史貼文 | 相似點 | 表現（相對你的基準） | 它說明什麼 |
（最像的貼文、高表現類比、近期疲勞各一組；沒有可靠相似貼文就說沒有）

### 留言類型反推
- 這些貼文真實留言的主要類型（已標記 n 則）：
- 權重被拉高或壓低的 agents，以及來源（留言分布 / 互動形狀 / 推測）：
- 只能推測、資料不足的地方：

### Agents（模擬）
| Agent | 權重（來源） | 停 | 讀完 | 留言 | 收藏/轉發 | 最大負面 | 一個改法 |
（推測型 agent 要標示；棄權的 agent 寫明原因）

### 留言區預測（模擬）
- 類型：[求教 / 抬槓 / 共鳴 / 冷場 / 質疑]，原因：
- 過去真實留言中的同類例子（只引用真實留言並附貼文）：
- 對第二波的影響：

### 分層
| Stop | Depth | Discourse | Spread | 疲勞風險 | AI 味風險 |
（每格 low/mid/high，被證據上限壓低的格子註明原因）

### 反事實改稿
| 干預 | 會動的層級 | 會贏回的 agents |

### 最划算改法
[只選一個]

### 只改三處
1. [位置]：[改法]：[影響哪個 agent / 層級]
2.
3.

### 信心與資料路徑
- 信心與原因：
- 資料路徑 / 相似貼文 n / 已標記留言 n：
- 最大的不確定：
- 執行方式：獨立 context（subagent）/ 同一 context（已把信心降一級）
- 已存入 audience_runs.jsonl：[run_id]
```

Rules for the writer: never present a 模擬 reaction as something a reader said; never quote a comment that is not in `audience_runs.jsonl` or the tracker; if the verdict is a top one, show the hook gate result right under it; with `Weak` or `Directional` confidence keep the agent blocks short and lead with the baseline.

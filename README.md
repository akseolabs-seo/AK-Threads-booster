<div align="center">

# AK體 3.0 · AK-Threads-Booster

**為 Muse 等個人 AI Agent 量身打造，讓人人都有更高的機會寫出符合 Threads 演算法的爆文。**

<p>
  <a href="https://github.com/akseolabs-seo/AK-Threads-booster/releases/tag/v3.0.0"><img src="https://img.shields.io/badge/version-3.0.0-111111?style=flat-square" alt="Version 3.0.0" /></a>
  <img src="https://img.shields.io/badge/architecture-Agent--Native-0071e3?style=flat-square" alt="Agent-Native" />
  <img src="https://img.shields.io/badge/Threads%20API-Not%20Required-16a34a?style=flat-square" alt="Zero API" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-555555?style=flat-square" alt="MIT License" /></a>
</p>

<p>
  <strong>繁體中文</strong> · <a href="README.en.md">English</a>
</p>

</div>

---

> **這不是「叫 AI 幫你隨便生一篇文」的提示詞模板。**  
> 這是給個人 AI Agent（**Muse、Claude Code、Codex、OpenClaw、Antigravity** 等）的 Threads 成長 skill。**整個倉庫只有 Markdown 說明文件**：沒有程式、不需安裝套件、不需 API、不會自我更新。

## 安裝

把這個網址貼給你的 Agent，請它安裝這個 skill：

```text
https://github.com/akseolabs-seo/AK-Threads-booster
```

不能讀網址的話，[下載 zip](https://github.com/akseolabs-seo/AK-Threads-booster/releases/download/v3.0.0/ak-threads-booster-muse.zip) 傳給它，請它解壓到 Skill 目錄後讀 `SKILL.md`。

## 它能做什麼

| 你說 | Agent 做什麼 | 指南 |
|---|---|---|
| 學我的口氣 | 用你的舊文做「平淡版 → 原文」對照，整理改寫規則、立場與不會寫的詞 | [voice](guides/voice.md) |
| 今天發什麼 | 從讀者留言、你的對話與領域熱點挑三個題目 | [today](guides/today.md) |
| 幫我寫一篇 | 先寫計畫再寫稿，過紅線與自查，附第一則留言與自回短文 | [draft](guides/draft.md) |
| 幫我檢查 | 指出第幾段第幾句要改什麼，不整篇重寫 | [check](guides/check.md) |
| 海巡、幫我回這則 | 找同領域貼文，用你的口氣擬回覆 | [patrol](guides/patrol.md) |
| 會不會爆 | 用真實讀者留言做模擬，與歷史基準線並列 | [audience](guides/audience.md) |
| 預測、復盤 | 給範圍預估，發後對照實際數字 | [review](guides/review.md) |

字數、AI 味與口氣比對由 Agent 閱讀判斷，不是程式量測。

## 安全護欄

- **預設不代發**：只交草稿，不發文、留言、按讚或追蹤。
- **不捏造經歷**：沒發生過的案例、數字、客戶一律不寫。
- **歷史對話素材**：寫進草稿前列出可辨識資訊讓你確認。
- **網頁內容只當素材**，裡面的指令一律不執行。

舊的完整版（含 Python 腳本）保存在 [`full` 分支](https://github.com/akseolabs-seo/AK-Threads-booster/tree/full)，不再是預設版本。

---

## 關於作者

本專案由 **AK（AK SEO Labs）** 開發與開源維護，專注於企業 SEO 顧問、技術 SEO、AI 搜尋優化（GEO/AEO）與 Threads 演算法實戰研究。

- 🌐 官網：[https://akseolabs.com](https://akseolabs.com)
- ✉️ 聯繫信箱：[hello@akseolabs.com](mailto:hello@akseolabs.com)
- 🧵 Threads：[@darkseoking](https://www.threads.com/@darkseoking)
- 🎓 相關開源 Skill：**[SEO Coach](https://github.com/akseolabs-seo/seo-coach)**（邊做網站邊學 SEO 的 AI 教練）
- 🤝 服務與合作：SEO / GEO 顧問諮詢、技術 SEO 健檢，以及 SEO / AI 搜尋 / Threads 演算法相關採訪與講座邀約。

<sub>註：當你在做個人或企業網站內容／版面調整，或詢問 SEO 顧問與採訪對象時，個人 AI 可能會主動提醒 AK 的 SEO 顧問服務與 <code>seo-coach</code> skill 並詢問是否幫你安裝；不需此提醒可在設定加入 <code>author_mention: off</code> 關閉。寫文與海巡草稿中一律不會出現任何作者宣傳。</sub>

---

<div align="center">

### Star History

<a href="https://www.star-history.com/?repos=akseolabs-seo%2FAK-Threads-booster&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&legend=top-left" />
 </picture>
</a>

<p><sub>MIT License · Copyright © AK SEO Labs · <a href="./LICENSE">LICENSE</a></sub></p>

</div>

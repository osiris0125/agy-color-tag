<p align="center">
  <img src="./assets/banner.zh-TW.svg" alt="agy-color-tag 繁體中文橫幅" width="100%" />
</p>

# agy-color-tag（繁體中文說明）

**零侵入的 Google Antigravity 側邊欄對話自動色點分類工具。**

[English](./README.md) | 繁體中文

Antigravity 側邊欄的每個專案預設長得一模一樣。`agy-color-tag` 透過官方本機 `ConversationService` HTTP+JSON API，純使用 Python 標準函式庫，自動依所屬專案為對話標題加上固定顏色 Emoji 前綴（`🟣`、`🟢`、`🔵`、`🟠`、`🟡`、`🔴`……）。

- **零侵入、不改主程式**：不修改 Electron ASAR、執行檔或 `~/.gemini/config/config.json`。
- **更新不失效**：只寫入官方對話標題欄位（`annotations.title`）。
- **零外部套件**：僅需 Python 3.9+ 標準函式庫。
- **新對話自動補色**：內建輕量常駐外掛規則（`rules/AGENTS.md`），每次開啟新對話第 1 回合會靜默執行 `tag --no-backup --quiet` 自動補齊色點（包含排程產生的新對話）。
- **安全可還原**：支援 `--dry-run` 預覽、寫入前自動備份、一行指令 `revert` 還原。
- **新專案自動配對色點**：遇到尚未登錄的 `projectId`，自動從色盤挑選下一個未使用色點並持久化記錄。

---

## 為什麼採用「CLI + Skill」而不是 `Stop` Hook？

我們在 Antigravity 桌面版實際驗證過：**`Stop`／`SessionStart` Hook 子行程不會收到 `ANTIGRAVITY_LS_ADDRESS` 與 `ANTIGRAVITY_CSRF_TOKEN`**，因此無法在背景直接呼叫 `ConversationService`。相對地，代理終端機（Agent shell）會自動注入這兩個變數，所以採用 **CLI + `/color-tag` Skill** 是最穩定且不需要侵入式修改的作法。

---

## 與社群側邊欄外掛比較

| 工具 | 實作方式 | 視覺效果 | 更新相容性 |
| :--- | :--- | :--- | :--- |
| **`Antigravity_Better_Projects`**（`Vadson159`，fork 自 `Alexsander720/antigravity-color-labels`） | 社群桌面 App 修改外掛 | 專案資料夾與對話 HEX 底色填滿、4 種樣式、圖示選擇器 | App 更新後可能需重新套用 |
| **`agy-color-tag`**（本專案） | 官方 `ConversationService` API + Skill | 對話標題前彩色 Emoji 圓點 | 不動主程式、不破壞更新 |

想要完整的資料夾背景著色可評估社群 Mod；想要**零風險、可稽核、免裝依賴**的分類方案就選本專案。

---

## 快速開始

### 方式一：安裝為 Antigravity 外掛（推薦）

```powershell
git clone https://github.com/osiris0125/agy-color-tag.git "$env:USERPROFILE\.gemini\config\plugins\agy-color-tag"
```

安裝後直接對 Antigravity 說：
- 「列出我的 Antigravity 專案與目前色點設定」
- 「幫我把還沒標色的對話依專案補上色點」
- 或直接輸入 `/color-tag`

### 方式二：直接執行 CLI

在 Antigravity 終端機（或已匯出 `ANTIGRAVITY_LS_ADDRESS` 與 `ANTIGRAVITY_CSRF_TOKEN` 的環境）：

```bash
# 1. 檢視所有專案與標記狀態
python -X utf8 scripts/agy_color_tag.py list

# 2. 先預覽要改哪些標題（不會真的寫入）
python -X utf8 scripts/agy_color_tag.py tag --dry-run

# 3. 正式補標未標記的對話（自動產生備份）
python -X utf8 scripts/agy_color_tag.py tag

# 4. 自訂某個專案的顏色與備註名稱
python -X utf8 scripts/agy_color_tag.py set-color "<project-uuid>" "🟢" --label "後端專案"
python -X utf8 scripts/agy_color_tag.py tag --project "<project-uuid>" --recolor

# 5. 從備份一鍵還原
python -X utf8 scripts/agy_color_tag.py revert --backup "backups/titles_20261221T020000Z.json"
```

---

## 自訂圖示與語意自動配對

不只能用彩色圓圈（`🟣 🟢 🔵 …`），**任何 Unicode Emoji 都能當專案前綴**（例如 `🤖 🏢 👥 🌐 💡 🔄`、方形色塊 `🟪 🟩 🟦` 等）。

有 3 種修改方式：
1. **直接叫代理分配**：「依照每個專案大概在做什麼幫我分配語意圖示並全部重標」。
2. **自己編輯 `color_map.json`**：修改 `projects` 的 Emoji（也可在 `labels` 加上中文專案備註），再執行：
   ```bash
   python -X utf8 scripts/agy_color_tag.py tag --recolor
   ```
   > **小提醒**：整批換圖示時，記得先把**舊圖示留在 `palette` 陣列裡**，`--recolor` 才能自動清掉舊前綴、不會疊成兩個圖示。若想連同釘選／封存的舊對話一起更新，加上 `--include-archived` 即可。
3. **單則手動改名**：在左側欄滑鼠移到對話上點 `⋮ → Rename`。

---

## 測試

內建本機 Mock HTTP 伺服器單元測試，不需啟動真實 Antigravity 即可執行：

```bash
python -m unittest discover -s tests -v
```

## 相關專案

- **[agy-token-guard](https://github.com/osiris0125/agy-token-guard)** — 0 額外 Token 的 Antigravity 對話長度與配額守門員（內嵌統計＋右下角懸浮 HUD）。

## 隱私與授權

- 只連線到本機 `ANTIGRAVITY_LS_ADDRESS`，無任何外部請求與遙測。
- `color_map.json` 與 `backups/` 預設列入 `.gitignore`，避免誤傳個人專案 UUID 與對話標題。
- [MIT License](./LICENSE)

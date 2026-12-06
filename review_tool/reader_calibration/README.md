# 讀者校準考題

出廠驗收（`util/reader_review.py`）的盲讀者是 AI，可能漏掉真讀者會卡住的地方。
真讀者找到、驗收卻沒抓到的問題，加進 `cases.yaml` 當考題；跑 `python util/reader_review.py --calibrate`
看盲讀者能不能抓到。抓不到就先調讀者設定與 prompt，再看要不要改寫作規則。

## 加一題

在 `cases.yaml` 的 `cases:` 加一項：

- `name`：考題名稱（輸出檔名用）。
- `git_ref`、`path`：有問題的那一版稿在 git 的版本與路徑，程式用 `git show <git_ref>:<path>` 取出，
  只取「本章整理」。
- `expect`：正則清單，每項代表真讀者指出的一個問題；盲讀者的回覆裡找得到才算命中。
- `note`：誰在什麼時候回饋了什麼，以及這題要驗證什麼。

校準用的就是驗收讀者的 prompt（逐單元「答」「卡住」、跨單元問題清單、BLOCKING），不給標準答案；
文字照當時讀者看到的樣子：英文照原樣、卡片拿掉、wiki 連結只留顯示文字，小標清單從那份舊稿自己抓。
兩位讀者（Codex、Gemini）的回覆合起來算命中（驗收時任何一位標出的阻擋都算數），也會分別列出每位命中哪幾項。

```
python util/reader_review.py --calibrate                  # 預設兩位都跑
python util/reader_review.py --calibrate --readers codex
```

回覆放在 `.tmp/reader_review/calibrate_<name>_<讀者>.md`。命中率低代表驗收會漏掉這類問題。

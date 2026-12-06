#!/usr/bin/env python3
"""人工模式 wrapper：agent（Claude Code）當模型，整條 run_chapter 流程不打任何 API。

用法（每章三步，依序）：

  python util/run_chapter_manual.py prompts 民數記 5
      P2 resolve ＋ 把 M3/M6 的「實際 prompt」（白名單、字數門檻、來源 URL 對照
      都已代入本章值）落地到 .tmp/第5章/manual/*.prompt.md，並產生 source-kind-aware
      sources.md：四套 commentary 由 agent 讀原檔全文；STEP 全檔走 machine gate，
      prompt 只帶 task-aware projection。另寫 prompt_metrics.json。不呼叫模型。

  （agent 依 prompt 規格手寫 .tmp/第5章/entry_content/<name>.yaml；條目寫齊後
    重跑 prompts 重生 chapter_content.prompt.md——白名單含實建條目名——再手寫
    chapter_content.yaml，organization 用 YAML | 字面區塊。）

  python util/run_chapter_manual.py check 民數記 5
      對手寫 payload 補跑 fresh 路徑同一套驗證（resume 路徑會繞過 call_model 的
      validate 迴圈，這裡把那道閘門找回來）。

  python util/run_chapter_manual.py run 民數記 5
      原版 orchestrator 跑完 M5/P3/P4 與全部護欄；模型步驟一旦被觸發＝缺 payload，
      guard runner 直接報錯，保證零 API 呼叫。

設計原則：不複製 run_chapter.py 的邏輯——一律 import 原版的步驟與驗證函式，
原版護欄演化時這裡自動跟上。wrapper 只補人工路徑的三個已知缺口：
  1. resume 路徑繞過 call_model 的 validate 迴圈（見 run_chapter.chapter_content_step
     內的注記）→ check 指令對手寫 payload 補跑同一套 validator；
  2. require_sources 空來源護欄只在「要呼叫模型前」觸發，resume 路徑不會跑到
     → prompts／check 都前置明跑（利/民/申全毀的根因，見 memory）；
  3. _invalidate_stale／_invalidate_after_entry 會連鎖作廢手寫 payload
     → 各指令跑前先讀-only 模擬，會動到手寫產物時擋下並說明修法，不靜默毀工；
       真的作廢時 run_chapter 也只把產物搬到 .tmp/第x章/.trash/<UTC 時戳>/，不直接刪。
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

import check_claims
import check_prompt_read
import check_readability
import check_layers
import check_source_read
import run_chapter as rc
from model_client import ModelError, ModelValidationError
from source_excerpts import SourceError

# _batch_entry_prompt 只有重試輪才有的回饋區塊標頭；PromptCapture 據此只收第一輪乾淨版
FEEDBACK_MARKER = "【上一輪這些條目未通過驗證"
CAPTURE_MSG = "（人工模式）prompt 已輸出，等待 agent 手寫 payload"
PROMPT_DIR = "manual"
# 手寫產物節點：被作廢＝毀掉 agent 已寫的內容，刪除前必須明示確認
HAND_NODES = ("entry_content", "chapter_content.yaml")

# 真正落地給作者的 prompt 只保留內容責任，不把驗證器的實作方式變成寫作套路。
_M6_QUOTE_STYLE_RE = re.compile(
    r"- 所有輸出用繁體中文，但「」是逐字宣告而不是強調記號：引用英文來源.*?"
    r"只有原文用字本身是重點時，才以括號附註原文詞。\n",
    re.S,
)
_M6_DIRECT_QUOTE_RE = re.compile(
    r"- 引述註釋請「直接引原話」並標明是哪一家.*?"
    r"某一家在某處沒有說法，就不要替他生一個。\n",
    re.S,
)


_M6_QUOTE_RULE = (
    "- 所有輸出用繁體中文。引用英文來源（KC、BH）時，英文原句放進「」（要引完整的句子）、"
    "繁體中文翻譯緊接放在（）內；或具名轉述、不加引號。不可把中譯放進「」。"
    "中譯保留原意、不照字面翻，拿掉英文單獨讀也要通（網站只顯示中譯、英文收成按鈕），"
    "不加原句沒有的主張。\n"
    "- 「」只放逐字引文（經文或註釋原句），不可拿來標重點詞；要讓讀者注意某個詞，"
    "改用單獨出現的『』（例如這段講的是『割禮』），一段最多一兩個。「」裡又引到的話照慣例用『』。\n"
)

# 原版 M3／M6 prompt 的「輸出格式」寫的是 API 路徑的回覆解析格式（YAML 陣列、
# ===ORGANIZATION=== 分隔線）；手寫模式的 payload 是檔案，check／run 只讀
# entry_content/<name>.yaml 與 chapter_content.yaml，落地時換成檔案格式。
_M3_REPLY_EXAMPLE_HEADING = "【輸出格式範例——照此結構輸出一個 YAML 陣列】"
_M3_FILE_EXAMPLE_HEADING = (
    "【檔案格式範例——下例是陣列元素的寫法；手寫時每個條目各存一個 "
    "entry_content/<name>.yaml（檔名＝name），檔案內容是單一 mapping，"
    "去掉開頭的「- 」與那一層縮排】"
)
_M3_REPLY_RULE = "【輸出】只輸出一個 YAML 陣列（每個元素以 - 開頭），不要任何說明文字。"
_M3_FILE_RULE = "【檔案】每個條目一個檔，不要把多個條目寫進同一個陣列檔。"
_M6_ORG_REPLY_RE = re.compile(
    r"organization（本章整理）用「裸 markdown」直接寫在分隔線之後.*?"
    r"照一般 markdown 寫即可。\n",
    re.S,
)
_M6_ORG_FILE_RULE = (
    "organization（本章整理）寫在 chapter_content.yaml 的 organization 欄位，"
    "用 YAML 字面區塊（`organization: |`，換行後整段縮排兩格）；區塊內照一般 "
    "markdown 寫 mermaid／表格／callout。\n"
)
_M6_REPLY_FORMAT_RE = re.compile(
    r"【輸出格式，極重要】.*?```yaml\nbook: (?P<book>[^\n]*)\nchapter: (?P<chapter>[^\n]*)\n"
    r".*?### 標題二（v7-13）\n文字…\n\n",
    re.S,
)


def _m6_file_format(match):
    book, chapter = match.group("book"), match.group("chapter")
    return (
        f"【檔案格式】寫成 .tmp/第{chapter}章/chapter_content.yaml，頂層只有 book、"
        f"chapter、knowledge_nodes、organization 四個鍵，例如：\n"
        f"```yaml\nbook: {book}\nchapter: {chapter}\n"
        f"knowledge_nodes:\n  神學: [山上的樣式]\n  原文: [皂莢木（atzei shittim）]\n"
        f"organization: |\n  ### 標題一（v1-6）\n"
        f"  文字…神吩咐用 [[皂莢木（atzei shittim）|皂莢木]] 做櫃…\n\n"
        f"  ### 標題二（v7-13）\n  文字…\n```\n"
    )


def neutralize_authoring_prompt(prompt: str) -> str:
    """移除會迫使作者刻意配合驗證器的寫作指令；保留來源忠實度責任。

    也把 API 路徑的回覆解析格式換成手寫模式實際讀取的檔案格式。
    """
    prompt = _M6_QUOTE_STYLE_RE.sub(lambda _m: _M6_QUOTE_RULE, prompt)
    prompt = _M6_DIRECT_QUOTE_RE.sub(
        "- 註釋來源歸屬必須正確；標明某一家時，內容必須由該來源支持；來源未提就不要歸給它。\n",
        prompt,
    )
    prompt = prompt.replace(_M3_REPLY_EXAMPLE_HEADING, _M3_FILE_EXAMPLE_HEADING)
    prompt = prompt.replace(_M3_REPLY_RULE, _M3_FILE_RULE)
    prompt = _M6_ORG_REPLY_RE.sub(lambda _m: _M6_ORG_FILE_RULE, prompt)
    prompt = _M6_REPLY_FORMAT_RE.sub(_m6_file_format, prompt)
    return prompt


def _utf8_console():
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 讀-only 模擬作廢：與 _invalidate_stale／_invalidate_after_entry 同判準、不動手
# --------------------------------------------------------------------------- #
def simulate_invalidation(ctx):
    """回傳 (stale_removed, after_entry_removed)：實跑時將被刪除的既存節點。

    對應實跑的三輪作廢：_invalidate_stale（candidates → link_plan）、
    _invalidate_after_plan（plan 的 C 名單／可連白名單 → entry_content、
    chapter_content；plan 整檔 → verse_links）、_invalidate_after_entry
    （條目名稱＋aliases → chapter_content、verse_links）。人工路徑
    entry_content_step 是 no-op（payload 都已存在），故「現在的指紋」就是屆時
    比對用的指紋。

    改 surfaces 之類只影響 verse_links 的編輯不會再宣告手寫 payload 被作廢；但
    只要預測不出屆時的 plan，一律退回舊的保守宣告，寧可多警告也不靜默毀工。
    """
    prev = rc._load_pipeline_state(ctx)
    dirty, stale_removed = set(), []
    for out_key, inputs in rc._PIPELINE_STAGES:
        stale = False
        for inp in inputs:
            if inp in dirty:
                stale = True
                break
            if inp in prev and rc._node_fingerprint(rc._node_path(ctx, inp)) != prev[inp]:
                stale = True
                break
        if stale:
            dirty.add(out_key)
            if rc._node_path(ctx, out_key).exists():
                stale_removed.append(out_key)

    # plan 以下的三條邊由 _invalidate_after_plan 在 plan 重生之後才比對，所以這裡
    # 也必須拿「屆時的 plan」來預測。plan 會重生時就在記憶體裡重跑一次 resolve
    # （不寫檔、不做語義標註），算不出來就退回保守宣告，寧可多警告。
    plan = _plan_after_run(ctx, regenerate="link_plan.yaml" in dirty)
    for out_key, key, kind in (
        ("entry_content", rc._PLAN_ENTRIES_KEY, "entries"),
        ("chapter_content.yaml", rc._PLAN_WHITELIST_KEY, "whitelist"),
    ):
        if out_key in dirty or not rc._node_path(ctx, out_key).exists():
            continue
        current = rc.plan_projection(plan, kind) if plan is not None else None
        if current is None:               # 投影不可用 → 與實跑一致，退回整檔比對
            key = "link_plan.yaml"
            current = rc._node_fingerprint(rc._node_path(ctx, "link_plan.yaml"))
            if "link_plan.yaml" in dirty:
                # plan 會重生但預測不出新內容 → 保守宣告會被作廢
                dirty.add(out_key)
                stale_removed.append(out_key)
                continue
        if key not in prev or current is None:
            continue
        if current != prev[key]:
            dirty.add(out_key)
            stale_removed.append(out_key)
    if "verse_links.yaml" not in dirty and rc._node_path(ctx, "verse_links.yaml").exists():
        if "link_plan.yaml" in dirty or (
            "link_plan.yaml" in prev
            and rc._node_fingerprint(rc._node_path(ctx, "link_plan.yaml")) != prev["link_plan.yaml"]
        ):
            dirty.add("verse_links.yaml")
            stale_removed.append("verse_links.yaml")

    after_entry_removed = []
    entry_dir = rc._node_path(ctx, "entry_content")
    identity = rc._entry_projection(entry_dir)
    for key_out in ("chapter_content.yaml", "verse_links.yaml"):
        if key_out in dirty or not rc._node_path(ctx, key_out).exists():
            continue
        if identity is None or rc._ENTRY_IDENTITY_KEY not in prev:
            continue                       # 解析失敗或無基線 → 不預測
        if identity != prev[rc._ENTRY_IDENTITY_KEY]:
            after_entry_removed.append(key_out)
    return stale_removed, after_entry_removed


def _plan_after_run(ctx, regenerate):
    """實跑時 entry_content_step 會看到的 link_plan；算不出來回 None。"""
    if not regenerate:
        path = rc._node_path(ctx, "link_plan.yaml")
        if not path.exists():
            return None
        try:
            return rc._read_yaml(path)
        except (yaml.YAMLError, OSError):
            return None
    try:
        index = rc.resolver.load_index() if ctx.index is None else ctx.index
        homonyms = rc.resolver.load_homonyms() if ctx.homonyms is None else ctx.homonyms
        candidates = rc.resolver.load_candidates(ctx.book, ctx.chapter, root=ctx.root)
        plan = rc.resolver.resolve(
            candidates, index, ctx.book, ctx.chapter, root=ctx.root, homonyms=homonyms
        )
        return rc.resolver.build_plan_document(plan, ctx.book, ctx.chapter)
    except Exception:  # noqa: BLE001 — 預測失敗一律退回保守宣告
        return None


def _pending_entries(ctx, plan):
    """尚無對應 payload 的 C 類候選名（比對規則同 entry_content_step 的 done()）。"""
    existing = []
    out_dir = ctx.path("entry_content")
    if out_dir.exists():
        for path in sorted(out_dir.glob("*.yaml")):
            try:
                data = rc._read_yaml(path)
            except yaml.YAMLError:
                continue
            if isinstance(data, dict) and data.get("name"):
                existing.append(str(data["name"]))
    pending, seen = [], set()
    for entry in plan.get("C_new_formal", []) or []:
        if not isinstance(entry, dict) or not entry.get("name"):
            continue
        if entry["name"] in seen:
            continue
        seen.add(entry["name"])
        if rc._created_title(entry, existing) is None:
            pending.append(entry["name"])
    return pending


def _require_sources(ctx):
    """空來源護欄前置（resume 路徑不會自己跑到它）；manifest 無任何 OK 來源也算失敗。"""
    present = rc.source_excerpts.require_sources(ctx.path("source_manifest.md"), ctx.root)
    if not present:
        raise SourceError(
            f"source_manifest.md 沒有任何可用的 OK 來源——空來源下生成＝杜撰內容。"
            f"請先用 util/build_source_manifest.py 產生 manifest。"
            f"\n  manifest：{ctx.path('source_manifest.md')}"
        )
    return present


def _require_candidate_similarity(ctx):
    """候選語義近鄰報告硬性前置閘門：報告缺失、過期或 production disabled 時禁止進入 resolve 與 prompt 生成。"""
    try:
        from .check_chapter_files import check_candidate_similarity_readiness
    except ImportError:
        from check_chapter_files import check_candidate_similarity_readiness

    ok, hint, status, warning = check_candidate_similarity_readiness(
        ctx.book, ctx.chapter, root=ctx.root, production=True
    )
    if not ok:
        raise SourceError(
            f"candidate_similarity.md 不存在或已過期／檢查未通過（{hint}）。\n"
            f"  請先執行：python util/semantic_lookup.py --candidates {ctx.book} {ctx.chapter}\n"
            f"  檢視 ⚠ 項目並確認候選後，再重跑 run_chapter_manual.py prompts。"
        )
    if warning:
        print(f"⚠️ {warning}")


# --------------------------------------------------------------------------- #
# prompts
# --------------------------------------------------------------------------- #
class PromptCapture:
    """假 runner：prompt 落地成檔後以 ModelValidationError 中止該次呼叫。

    M3 由 _run_entry_batch 的 except ModelValidationError 接住（整批記為失敗、
    續跑下一批）、M6 由 _model_step 接住（記 manual_review、回 None），流程不會炸；
    dump 造成的假性 manual_review 由 cmd_prompts 過濾。重試輪的回饋版 prompt
    （帶 FEEDBACK_MARKER）不落地，每批只留第一輪乾淨版。
    """

    def __init__(self, out_dir, stem, ctx=None):
        self.out_dir = out_dir
        self.stem = stem
        self.ctx = ctx
        self.written = []
        self.metrics = []

    def __call__(self, prompt):
        if FEEDBACK_MARKER not in prompt:
            prompt = neutralize_authoring_prompt(prompt)
            self.out_dir.mkdir(parents=True, exist_ok=True)
            if self.stem == "chapter_content":
                path = self.out_dir / "chapter_content.prompt.md"
            else:
                path = self.out_dir / f"{self.stem}_{len(self.written) + 1}.prompt.md"
            path.write_text(prompt, encoding="utf-8")
            if path not in self.written:
                self.written.append(path)
                snapshot = getattr(self.ctx, "_last_prompt_context", None) if self.ctx else None
                before_prompt = prompt
                if snapshot and snapshot.text in prompt:
                    before_prompt = prompt.replace(
                        snapshot.text, snapshot.legacy_full_text, 1
                    )
                    old_heading = (
                        "【本章全部來源）】" if self.stem == "entry_batch"
                        else "【本章全部來源】"
                    )
                    before_prompt = before_prompt.replace(
                        "【本章來源 context】", old_heading, 1
                    )
                self.metrics.append({
                    "stage": self.stem,
                    "path": path.name,
                    "before": {
                        "chars": len(before_prompt),
                        "bytes": len(before_prompt.encode("utf-8")),
                    },
                    "after": {
                        "chars": len(prompt),
                        "bytes": len(prompt.encode("utf-8")),
                    },
                    "commentary_bodies_omitted": list(
                        snapshot.commentary_omitted if snapshot else ()
                    ),
                    "step": list(snapshot.step_metrics if snapshot else ()),
                })
        raise ModelValidationError(CAPTURE_MSG)


def cmd_prompts(args):
    ctx = rc.ChapterContext(args.book, args.chapter, root=getattr(args, "root", rc.ROOT))
    stale_removed, _ = simulate_invalidation(ctx)
    hand_hit = [k for k in stale_removed if k in HAND_NODES]
    if hand_hit and not args.confirm_stale:
        print("⚠️ 上游（link_candidates 等）已改動，重跑會作廢下列產物"
              "（搬到 .tmp/第%d章/.trash/<UTC 時戳>/，非直接刪除）：" % ctx.chapter)
        for key in stale_removed:
            print(f"   - {key}" + ("（手寫，作廢後要重寫）" if key in HAND_NODES else ""))
        print("確認要作廢請加 --confirm-stale；不想作廢就先還原上游改動。")
        print("誤作廢時可從 .trash/<最新時戳>/ 取回；--confirm-stale 後回報會列出搬移清單。")
        return 1
    _require_sources(ctx)
    _require_candidate_similarity(ctx)

    # Always leave the reading plan first.  If STEP validation fails below,
    # the Agent can still see the exact formal paths to repair, while stale
    # prompt/metrics files cannot be mistaken for current output.
    manual_dir = ctx.path(PROMPT_DIR)
    manual_dir.mkdir(parents=True, exist_ok=True)
    for old in manual_dir.glob("*.prompt.md"):
        old.unlink()
    metrics_path = manual_dir / "prompt_metrics.json"
    if metrics_path.exists():
        metrics_path.unlink()
    (manual_dir / "sources.md").write_text(
        rc.source_excerpts.render_source_reading_plan(
            ctx.path("source_manifest.md"), ctx.root
        ),
        encoding="utf-8",
    )

    step_problems, _step_receipts = check_source_read.validate_structured_sources(
        ctx.book, ctx.chapter, root=ctx.root, write_receipt=True
    )
    if step_problems:
        raise SourceError(
            "STEP machine validation 未通過；不產生可能缺漏原文證據的 M3/M6 prompt：\n  - "
            + "\n  - ".join(step_problems)
        )
    rc._invalidate_stale(ctx)
    plan = rc.resolve_step(ctx)  # runner 尚未注入 → 語義附註照常嘗試（端點不通自動略過）
    # plan 對下游的作廢必須在這裡就做掉。少了這一步，下面回寫基線會把「plan 變過」
    # 的證據一併抹掉，run 於是判定乾淨而沿用上一輪的 verse_links.yaml——那正是
    # 「該連的沒連、六道閘門全綠」那一型靜默失效（民20 實測整章只渲染出 4 個連結）。
    rc._invalidate_after_plan(ctx)
    # prompts 已經把當前的 candidates 消化成這份 plan，基線必須跟著前進。
    # 少了這一步，改過 candidates 之後 run 會永遠認為上游是髒的而拒絕執行，
    # 而 prompts 又不會清掉那個狀態——兩個指令互踢，只能手改 pipeline_state.json。
    # 只回寫上游兩個節點：手寫的 entry_content／chapter_content 基線仍由 run 收尾
    # 時決定，否則「先寫條目、後寫本章整理」的正常順序會被誤判成條目晚改。
    rc.save_pipeline_nodes(ctx, ("link_candidates.yaml", "link_candidates.md", "link_plan.yaml"))

    trashed = [n for n in ctx.notes if n.startswith(rc._TRASH_NOTE_PREFIX)]
    if trashed:
        print("↻ 已作廢過期下游（搬到回收區，未刪除）：")
        for note in trashed:
            print(f"   - {note}")

    cap_entry = PromptCapture(manual_dir, "entry_batch", ctx=ctx)
    ctx.runner = cap_entry
    batch_size = args.batch_size if getattr(args, "batch_size", None) is not None else 99999
    rc.entry_content_step(
        ctx, plan, batch_size=batch_size,
        source_context_policy=rc.source_excerpts.MANUAL_PROJECTED,
    )
    cap_chapter = PromptCapture(manual_dir, "chapter_content", ctx=ctx)
    ctx.runner = cap_chapter
    rc.chapter_content_step(
        ctx, plan, source_context_policy=rc.source_excerpts.MANUAL_PROJECTED,
    )

    prompt_metrics = {
        "version": 1,
        "book": ctx.book,
        "chapter": ctx.chapter,
        "measurement": "Unicode code points (chars) and UTF-8 bytes; no token estimate",
        "prompts": cap_entry.metrics + cap_chapter.metrics,
    }
    metrics_path.write_text(
        json.dumps(prompt_metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # dump 過程的假性 manual_review（批次「失敗」與 M6 的 CAPTURE_MSG）不是真問題
    leftovers = [
        item for item in ctx.manual_review
        if CAPTURE_MSG not in item and "批量重做後仍不合格" not in item
    ]
    pending = _pending_entries(ctx, plan)
    chapter_done = ctx.path("chapter_content.yaml").exists()

    print(f"✅ prompts 完成：{ctx.book} 第{ctx.chapter}章")
    print(f"   來源清單：{manual_dir / 'sources.md'}")
    for path in cap_entry.written + cap_chapter.written:
        print(f"   prompt：{path}")
    print(f"   metrics：{metrics_path}")
    for metric in prompt_metrics["prompts"]:
        before = metric["before"]
        after = metric["after"]
        reduction = (1 - after["chars"] / before["chars"]) * 100 if before["chars"] else 0
        print(
            f"   {metric['path']}：before {before['chars']} chars/{before['bytes']} bytes；"
            f"after {after['chars']} chars/{after['bytes']} bytes；reduction {reduction:.1f}%"
        )
        for omitted in metric["commentary_bodies_omitted"]:
            print(
                f"     omitted {omitted['label']}：{omitted['chars']} chars/"
                f"{omitted['bytes']} bytes（{omitted['path']}）"
            )
        for step in metric["step"]:
            step_reduction = (
                (1 - step["projected_chars"] / step["raw_chars"]) * 100
                if step["raw_chars"] else 0
            )
            print(
                f"     STEP {step['raw_chars']}→{step['projected_chars']} chars "
                f"({step_reduction:.1f}% reduction), verses={step['selected_verses']}"
            )
    if pending:
        print(f"   待寫條目 payload（{len(pending)} 個）→ {ctx.path('entry_content')}\\<name>.yaml：")
        for name in pending:
            print(f"     - {name}")
    else:
        print("   條目 payload 已齊（無待寫 C 類候選）")
    if chapter_done:
        print("   chapter_content.yaml 已存在（要重寫請先手動刪除再重跑 prompts）")
    elif pending:
        print("   ⚠️ chapter_content.prompt.md 的可連白名單「不含尚未寫的條目」——"
              "條目寫齊後重跑 prompts 重生它，再寫本章整理")
    else:
        print(f"   待寫 chapter_content.yaml → {ctx.path('chapter_content.yaml')}"
              "（organization 用 YAML | 字面區塊；knowledge_nodes 不要預包 [[ ]]）")
    for item in leftovers:
        print(f"   ⚠️ {item}")
    print(f"   下一步：寫完 payload 後 python util/run_chapter_manual.py check {args.book} {args.chapter}")
    return 0


# --------------------------------------------------------------------------- #
# check：fresh 路徑同一套驗證，補 resume 路徑繞過的閘門
# --------------------------------------------------------------------------- #
def _check_entries(ctx, plan, problems, warnings):
    known = ctx.known_types()
    source_identities = rc.source_excerpts.manifest_source_identities(
        ctx.path("source_manifest.md"), ctx.root
    )
    allowed_urls = [item.url for item in source_identities if item.url.startswith("http")]

    payload_list = []
    out_dir = ctx.path("entry_content")
    if out_dir.exists():
        for path in sorted(out_dir.glob("*.yaml")):
            try:
                data = rc._read_yaml(path)
            except yaml.YAMLError as exc:
                problems.append(f"{path.name}: YAML 解析失敗（{exc}）")
                continue
            if not isinstance(data, dict) or not data.get("name"):
                problems.append(f"{path.name}: 必須是含 name 的物件 payload")
                continue
            name = str(data["name"])
            if rc.render_entry.safe_name(name) != name:
                problems.append(
                    f"{path.name}: name「{name}」含需正規化的字元（如半形冒號），"
                    f"請直接寫正規形（fresh 路徑會 safe_name 後才落檔）"
                )
            if path.stem != name:
                warnings.append(f"{path.name}: 檔名與 name「{name}」不一致（慣例：檔名＝name）")
            payload_list.append(data)

    seen = set()
    c_entries = []
    for entry in plan.get("C_new_formal", []) or []:
        if isinstance(entry, dict) and entry.get("name") and entry["name"] not in seen:
            seen.add(entry["name"])
            c_entries.append(entry)
    index = rc.resolver.load_index()
    planned_names = {rc.render_entry.safe_name(e["name"]) for e in c_entries}
    owners = rc._alias_owners(index, planned_names, {})
    matched_ids, pending = set(), []
    for entry in c_entries:
        payload = rc._match_payload(entry, payload_list)
        if payload is None:
            pending.append(entry["name"])
            continue
        matched_ids.add(id(payload))
        errs = rc.render_entry.validate_payload(payload, known_types=known)
        errs.extend(rc._entry_source_errors(
            payload, allowed_urls, source_identities=source_identities
        ))
        # fresh 路徑對撞名 alias 是自動剔除＋通知；人工路徑報出來讓 agent 自己改
        errs.extend(rc._entry_alias_errors(entry, payload, owners))
        if errs:
            for err in errs:
                problems.append(f"entry_content/{payload['name']}: {err}")
        else:
            rc._register_alias_owner(owners, payload)
    for payload in payload_list:
        if id(payload) not in matched_ids:
            problems.append(
                f"entry_content/{payload['name']}: 對不上任何 C 類候選"
                f"（payload name 必須能對回 link_plan 的候選名，否則整鏈靜默失效）"
            )
    if pending:
        warnings.append("尚缺 payload 的 C 類候選：" + "、".join(pending))


def _check_chapter(ctx, problems, warnings, rewrite_aliases=True):
    cc_path = ctx.path("chapter_content.yaml")
    if not cc_path.exists():
        warnings.append("chapter_content.yaml 尚未撰寫")
        return
    try:
        payload = rc._read_yaml(cc_path)
    except yaml.YAMLError as exc:
        problems.append(f"chapter_content.yaml: YAML 解析失敗（{exc}）")
        return
    if not isinstance(payload, dict):
        problems.append("chapter_content.yaml: 頂層必須是物件")
        return
    if payload.get("book") != ctx.book or payload.get("chapter") != ctx.chapter:
        problems.append(
            f"chapter_content.yaml: book/chapter 必須是 {ctx.book}/{ctx.chapter}"
            f"（目前 {payload.get('book')}/{payload.get('chapter')}）"
        )
    allowed_links = rc._reconstruct_allowed_links(ctx)
    alias_map = rc._allowed_alias_map(ctx, allowed_links)
    org_str = payload.get("organization")
    if isinstance(org_str, str) and rewrite_aliases and allowed_links:
        allowed_set = set(allowed_links)
        def _strip_link(match):
            full = match.group(0)
            target = match.group(1).split("|")[0].strip()
            display = match.group(1).split("|")[1].strip() if "|" in match.group(1) else target
            return full if target in allowed_set else display
        stripped_org = re.sub(r"\[\[([^\]]+)\]\]", _strip_link, org_str)
        if stripped_org != org_str:
            payload["organization"] = stripped_org
            rc._write_yaml(cc_path, payload)
            warnings.append("organization 中的非白名單連結 [[...]] 已自動剝離為純文字並回寫檔案")

    validator = rc._chapter_payload_validator(len(ctx.raw_verses()), allowed_links, alias_map)
    before = payload.get("organization")
    for err in validator(payload):
        problems.append(f"chapter_content.yaml: {err}")
    if payload.get("organization") != before and rewrite_aliases:
        # validator 內的 _rewrite_alias_links 把 [[alias]] 機械改寫成 [[全名|alias]]
        # ——fresh 路徑會把改寫後版本落檔，這裡比照回寫
        rc._write_yaml(cc_path, payload)
        warnings.append("organization 的 [[alias]] 已機械改寫為 [[全名|alias]] 並回寫檔案")
    elif payload.get("organization") != before:
        warnings.append("organization 有可機械改寫的 [[alias]]；本次 --no-rewrite 未寫檔")
    for err in rc._split_node_errors(ctx) + rc._merged_node_errors(ctx):
        problems.append(err)



# 可讀性報告裡會擋新章的項目（2026-11 對創～書六卷 211 章、3,363 條目實測都是 0）
READABILITY_CHAPTER_ERRORS = (("lead", "缺導覽段（第一個 ### 前要有一段不以來源代號開頭的白話導覽）"),
                              ("jargon", "STEP 寫法沒轉白話"), ("style", "AI 腔／對仗／編輯口吻"),
                              ("footnote", "一段 4 個以上帶來源的括號（註腳堆）"),
                              ("stack", "引號黏著引號（補字接成句子，或改用表格）"),
                              # 2026-12：本章整理的原文資料一律收進 > [!original]- 卡片（創1 範本）
                              ("orig", "原文（希伯來字、Strong 編號）寫在正文，要收進 > [!original]- 卡片"),
                              # 2026-12-07 創1 盲讀驗收：網站上括號裡只剩一串條目名、同一家掛名兩次。
                              # 舊章有 618／7 處，只擋新章；舊章在逐章改版時清到 0
                              ("linkparen", "括號裡只有連結（「（[[條目]]）」「（見[[條目]]）」），連結要掛在句子本來的詞上"),
                              ("doubleattr", "同一句先寫「X 說」、原句後的括號又掛 X，同一家只標一次"))
READABILITY_ENTRY_ERRORS = ("E-節", "E-STYLE", "E-JARGON")
# 只提醒：SAYLIST（創世記改版後仍有 14 段，改版標準是「看過、通常改到 0」）、小節以代號開頭、
# E-本章（已改版條目仍有 9 個，多是引句或專名裡的「本章」）、E-概述欠帳（啟發式）
READABILITY_ENTRY_WARNINGS = ("E-本章", "E-概述欠帳")


def _readability_issues(ctx):
    """chapter_content.yaml 的 organization 與 entry_content 的定義／主題發展，套 check_readability 的判準。"""
    errors, warns = [], []
    chapter_yaml = ctx.path("chapter_content.yaml")
    if chapter_yaml.exists():
        try:
            org = (rc._read_yaml(chapter_yaml) or {}).get("organization") or ""
        except Exception:
            org = ""
        if org.strip():
            row = check_readability.audit_organization(org)
            for key, label in READABILITY_CHAPTER_ERRORS:
                value = row[key]
                if key == "lead":
                    if not value:
                        errors.append(f"本章整理：{label}")
                elif value:
                    errors.append(f"本章整理：{label} {len(value)} 處（{str(value[0])[:40]}…）")
            if row["saylist"]:
                warns.append(f"可讀性提醒：本章整理 SAYLIST {len(row['saylist'])} 段（同一件事各家一句排成清單）："
                             + "；".join(s[:30] for s in row["saylist"][:3]))
            if row["open_label"]:
                warns.append(f"可讀性提醒：{len(row['open_label'])} 個小節的第一段以來源代號開頭")
            # 主題單元寫法（2026-12）：啟發式，一律提醒；讀者關（util/reader_review.py）再看一次
            for key, label in (("tableecho", "表格下面逐家重述（TABLEECHO）"),
                               ("quotechain", "連續幾段幾乎全是引文、沒有白話接起來（QUOTECHAIN）"),
                               ("transition", "「第N節接著寫……」轉場句（TRANSITION）")):
                if row[key]:
                    warns.append(f"可讀性提醒：本章整理 {label} {len(row[key])} 處："
                                 + "；".join(s[:30] for s in row[key][:3]))
    out_dir = ctx.path("entry_content")
    for path in sorted(out_dir.glob("*.yaml")) if out_dir.exists() else []:
        try:
            data = rc._read_yaml(path) or {}
        except Exception:
            continue
        text = f"## 定義\n{data.get('definition') or ''}\n## 主題發展\n{data.get('development') or ''}\n"
        row = check_readability.audit_entry(text)
        for code in READABILITY_ENTRY_ERRORS:
            if row[code]:
                errors.append(f"{path.name}：{code} {'、'.join(map(str, row[code][:3]))}")
        for code in READABILITY_ENTRY_WARNINGS:
            if row[code]:
                warns.append(f"可讀性提醒：{path.name} {code}")
    return errors, warns


def cmd_check(args):
    ctx = rc.ChapterContext(args.book, args.chapter, root=getattr(args, "root", rc.ROOT))
    problems, warnings = [], []
    stale_removed, after_removed = simulate_invalidation(ctx)
    if stale_removed or after_removed:
        warnings.append(
            "上游已改動，下列產物屬過期、實跑（prompts/run）會被作廢："
            + "、".join(stale_removed + after_removed)
        )
    try:
        _require_sources(ctx)
    except SourceError as exc:
        problems.append(str(exc))
    try:
        _require_candidate_similarity(ctx)
    except SourceError as exc:
        problems.append(str(exc))
    plan_path = ctx.path("link_plan.yaml")
    if not plan_path.exists():
        print("❌ 尚無 link_plan.yaml——先跑 prompts")
        return 1
    plan = rc._read_yaml(plan_path) or {}
    # source-kind-aware gate：commentary 驗全文逐字回執；STEP 驗完整結構與 receipt。
    problems.extend(check_source_read.check(args.book, args.chapter, root=ctx.root))
    # Prompt 規格檔全讀的機械閘門：沒有 Prompt 逐字回執就擋下（見 util/check_prompt_read.py 檔頭）
    problems.extend(check_prompt_read.check(args.book, args.chapter))
    _check_entries(ctx, plan, problems, warnings)
    _check_chapter(ctx, problems, warnings, rewrite_aliases=not args.no_rewrite)
    # 高風險早篩：查無出處的希伯來字母（P4 也會擋）與音譯複核（P4 也會提醒）
    problems.extend(rc._unsourced_hebrew_errors(ctx))
    warnings.extend(rc._transliteration_review(ctx))
    # STEP 照抄進正文（斜線詞形、英文欄位名）：新章擋下；已渲染過主檔的章做勘誤時只提醒
    step_msgs, step_total = rc._step_writing_issues(ctx)
    if step_msgs:
        new_chapter = not (rc.book_directory(ctx.root, ctx.book) / f"第{ctx.chapter}章.md").exists()
        head = f"STEP 寫法沒轉白話 {step_total} 處（寫法見 agent_maintenance_prompt.md〈STEP 原文資料寫給讀者看的寫法〉）"
        if step_total > len(step_msgs):
            head += f"，以下列前 {len(step_msgs)} 處"
        (problems if new_chapter else warnings).append(head + "：\n      " + "\n      ".join(step_msgs))
    # 不是原形的帶點音譯：程式判不準句子是不是在講詞形，新章只提醒
    if not (rc.book_directory(ctx.root, ctx.book) / f"第{ctx.chapter}章.md").exists():
        form_msgs, form_total = rc._step_form_issues(ctx)
        if form_msgs:
            warnings.append(f"STEP 詞形不是原形 {form_total} 處（講詞形意義的句子可保留，要有具名出處）：\n      "
                            + "\n      ".join(form_msgs))
    # 可讀性：判準與 check_readability 報告相同（新章 error、勘誤 warning；SAYLIST、概述欠帳等啟發式一律 warning）
    read_errors, read_warnings = _readability_issues(ctx)
    if read_errors:
        new_chapter = not (rc.book_directory(ctx.root, ctx.book) / f"第{ctx.chapter}章.md").exists()
        head = f"可讀性未過 {len(read_errors)} 項（判準見 util/check_readability.py）"
        (problems if new_chapter else warnings).append(head + "：\n      " + "\n      ".join(read_errors[:30]))
    warnings.extend(read_warnings)
    # 呈現檢查（網站把「」＋節數當經文上色，節數標錯是真錯）：新章 SCRQ 擋，其餘提醒
    cc_path = ctx.path("chapter_content.yaml")
    org_text = str((rc._read_yaml(cc_path) or {}).get("organization") or "") if cc_path.exists() else ""
    if org_text.strip():
        new_chapter = not (rc.book_directory(ctx.root, ctx.book) / f"第{ctx.chapter}章.md").exists()
        layer_errors, layer_warns = check_layers.issues_for_check(
            org_text, ctx.book, ctx.chapter, new_chapter, root=ctx.root)
        if layer_errors:
            problems.append(f"呈現檢查未過 {len(layer_errors)} 處（引句後的節數對不上經文；見 util/check_layers.py）：\n      "
                            + "\n      ".join(layer_errors[:30]))
        if layer_warns:
            warnings.append(f"呈現檢查提醒 {len(layer_warns)} 處（評語、沒登記的註釋書名、舊章節數）：\n      "
                            + "\n      ".join(layer_warns[:15]))
    # 轉述掛名要有查核回執、原句由程式回原檔驗到；絕對說法列經文反例候選（只提醒）
    claim_msgs, claim_total = check_claims.issues(ctx.book, ctx.chapter, root=ctx.root)
    if claim_msgs:
        new_chapter = not (rc.book_directory(ctx.root, ctx.book) / f"第{ctx.chapter}章.md").exists()
        head = (f"轉述掛名查核未過 {claim_total} 句（先跑 python util/check_claims.py {ctx.book} {ctx.chapter} judge，"
                "或照 claims_packet.md 手填 claims_receipt.json）")
        if claim_total > len(claim_msgs):
            head += f"，以下列前 {len(claim_msgs)} 句"
        (problems if new_chapter else warnings).append(head + "：\n      " + "\n      ".join(claim_msgs))
    for sent, term, hits in check_claims.counterexamples(ctx.book, ctx.chapter, root=ctx.root):
        warnings.append(f"絕對說法有經文反例候選：「{term}」也見於 {'、'.join(hits)}——{sent[:60]}")

    for item in warnings:
        print(f"⚠️ {item}")
    if problems:
        print(f"❌ check 未過（{len(problems)} 項）：")
        for item in problems:
            print(f"   - {item}")
        return 1
    print(f"✅ check 通過：{ctx.book} 第{ctx.chapter}章 手寫 payload 合格")
    print(f"   下一步：python util/run_chapter_manual.py run {args.book} {args.chapter}")
    return 0


# --------------------------------------------------------------------------- #
# run：原版 orchestrator ＋ guard runner（零 API 保證）
# --------------------------------------------------------------------------- #
def cmd_run(args):
    ctx = rc.ChapterContext(args.book, args.chapter, root=getattr(args, "root", rc.ROOT))
    _require_sources(ctx)
    _require_candidate_similarity(ctx)
    stale_removed, after_removed = simulate_invalidation(ctx)
    if "link_plan.yaml" in stale_removed or any(k in HAND_NODES for k in stale_removed):
        print("❌ 上游已改動，實跑會作廢：" + "、".join(stale_removed))
        print("   請改跑 prompts（它會執行作廢並重出提示），補齊 payload 後再 run。")
        return 1
    if "chapter_content.yaml" in after_removed and not args.keep_chapter:
        print("❌ entry_content 與基線不同：實跑會作廢 verse_links 與「手寫的 chapter_content.yaml」。")
        print("   若本章整理已反映最新條目（先跑 check 確認白名單仍過），加 --keep-chapter：")
        print("   保留 chapter_content、只重生 verse_links。否則請重跑 prompts 重寫本章整理。")
        return 1
    if after_removed and args.keep_chapter:
        # 條目定稿在後、本章整理寫於其後——更新基線宣告 chapter_content 已是新的；
        # verse_links 仍要重生（條目 aliases 可能已變，surface 詞彙表跟著變）
        rc.save_pipeline_nodes(ctx, ("entry_content",))
        verse_links = ctx.path("verse_links.yaml")
        if verse_links.exists():
            verse_links.unlink()
        print("⟳ 已更新 entry_content 基線並作廢 verse_links.yaml（將重生）；chapter_content.yaml 保留")

    plan_path = ctx.path("link_plan.yaml")
    if not plan_path.exists():
        print("❌ 尚無 link_plan.yaml——先跑 prompts")
        return 1
    plan = rc._read_yaml(plan_path) or {}
    pending = _pending_entries(ctx, plan)
    missing = [f"entry_content/{name}.yaml" for name in pending]
    if not ctx.path("chapter_content.yaml").exists():
        missing.append("chapter_content.yaml")
    if missing:
        print("❌ payload 未齊，缺：")
        for item in missing:
            print(f"   - {item}")
        print("   跑 prompts 取得對應 prompt 檔，手寫後先 check 再 run。")
        return 1

    def guard(prompt):
        raise ModelError(
            "人工模式不呼叫 API——模型步驟被觸發表示 payload 缺漏或中途被作廢，"
            "請重跑 prompts → 手寫 → check 後再 run"
        )

    result = rc.run_chapter(args.book, args.chapter, runner=guard)
    print(f"✅ 完成：寫入 {len(result['written'])} 檔，新增條目 {result['entry_count']}")
    for note in result.get("notes", []):
        print(f"ℹ️ {note}")
    if result["manual_review"]:
        print("⚠️ 需人工處理：")
        for item in result["manual_review"]:
            print(f"   - {item}")
        rc.remediation.print_fix_hints(
            rc._manual_review_hints(result["manual_review"], args.book, args.chapter)
        )
    if result["errors"]:
        print("❌ 結構驗證未過：")
        for item in result["errors"]:
            print(f"   - {item}")
        return 1
    return 0


def _outside_organization(text):
    """章節主檔去掉「本章整理」與參考資料之後的部分：經文、知識節點、導覽、附錄。"""
    text = rc.render_chapter.chapter_frontmatter.strip_frontmatter(text)
    return re.sub(r"## 本章整理\n.*?(?=\n<!-- appendix-links:start|\n<!-- chapter-navigation:start|\Z)",
                  "", text, flags=re.S)


def _replace_organization(payload_path, org_path):
    """把 chapter_content.yaml 的 organization 換成 org_path 的 markdown。

    只做文字替換（頭部 book／chapter／knowledge_nodes 原樣保留），不走 YAML
    round-trip——round-trip 會改寫作者的序列化風格，dump 出錯時還可能把檔案寫成 0 byte。
    """
    raw = payload_path.read_text(encoding="utf-8")
    if raw.count("organization: |") != 1:
        print("❌ chapter_content.yaml 的 organization 不是單一 `organization: |` 字面區塊，請手動替換")
        return False
    head = raw.split("organization: |", 1)[0]
    new = org_path.read_text(encoding="utf-8").strip()
    body = "\n".join(("  " + line) if line.strip() else "" for line in new.splitlines())
    out = head + "organization: |\n" + body + "\n"
    if str(yaml.safe_load(out).get("organization") or "").strip() != new:
        print("❌ 替換後 YAML 讀回的 organization 與檔案不同，未寫入")
        return False
    payload_path.write_text(out, encoding="utf-8", newline="\n")
    return True


def cmd_rerender(args):
    """只從現有 .tmp 的 chapter_content.yaml／verse_links.yaml 重新產生章節主檔。

    維護用：改了 organization（本章整理）之後要讓主檔跟上、並帶上程式產生的部分
    （參考資料、代號說明行），但不想重跑候選比對與條目流程——舊章的
    candidate_similarity.md 常是舊格式，check／run 會擋在那裡，而那一步與本章整理
    無關。不重生 verse_links、不渲染條目；地圖與附錄區塊照 render_step 的方式保留。
    經文段或知識節點若跟著變了，代表 yaml 與主檔原本就不同步，預設不寫入。
    """
    ctx = rc.ChapterContext(args.book, args.chapter, root=getattr(args, "root", rc.ROOT))
    _require_sources(ctx)
    missing = [n for n in ("chapter_content.yaml", "verse_links.yaml") if not ctx.path(n).exists()]
    if missing:
        print("❌ 缺 " + "、".join(missing) + "，無法只重新渲染；請走 prompts → check → run")
        return 1
    payload_path = ctx.path("chapter_content.yaml")
    payload_before = payload_path.read_bytes()
    if getattr(args, "organization_file", None):
        if not _replace_organization(payload_path, Path(args.organization_file)):
            return 1
    chapter_path = rc.book_directory(ctx.root, ctx.book) / f"第{ctx.chapter}章.md"
    before = chapter_path.read_text(encoding="utf-8") if chapter_path.exists() else ""
    chapter_content = rc._inject_references(ctx, rc._read_yaml(ctx.path("chapter_content.yaml")))
    verse_links = rc._read_yaml(ctx.path("verse_links.yaml"))
    plan = rc._read_yaml(ctx.path("link_plan.yaml")) or {}
    errors = rc.render_chapter.validate_verse_links(verse_links.get("links", []), ctx.raw_verses())
    errors += rc.render_chapter.validate_chapter_content(chapter_content)
    if errors:
        print("❌ payload 驗證未過：\n   - " + "\n   - ".join(errors))
        return 1
    written = rc.render_step(ctx, {}, verse_links, chapter_content, plan)
    if chapter_path not in written:
        print("❌ 章節未渲染：" + "；".join(ctx.manual_review))
        return 1
    after = chapter_path.read_text(encoding="utf-8")
    if before and _outside_organization(before) != _outside_organization(after) and not args.allow_outside:
        chapter_path.write_text(before, encoding="utf-8")
        payload_path.write_bytes(payload_before)
        print("❌ 經文段、知識節點或導覽也會跟著改變（yaml 與主檔原本就不同步），已還原主檔與 yaml，不寫入。")
        print("   先查明差異；確定要以 yaml 為準時加 --allow-outside。")
        return 1
    problems = rc._rendered_shape_errors(chapter_path)
    # 舊章的 candidate_similarity 格式會擋住 check，掛名護欄在這裡補跑。
    ctx.manual_review.extend(rc._quote_attribution_review(ctx))
    ctx.manual_review.extend(rc._gt_subsource_review(ctx))
    layer = check_layers.audit(check_layers.organization_of(after), ctx.book, ctx.chapter, ctx.root)
    if layer.findings:
        counts = "、".join(f"{r} {layer.count(r)}" for r in check_layers.RULES if layer.count(r))
        ctx.manual_review.append(f"呈現檢查還有 {counts}（python util/check_layers.py {ctx.book} {ctx.chapter} 看明細）")
    for item in ctx.manual_review:
        print(f"⚠️ {item}")
    if problems:
        print("❌ 渲染結果有格式問題：\n   - " + "\n   - ".join(problems))
        return 1
    print(f"✅ 已重新渲染：{chapter_path.relative_to(ctx.root).as_posix()}"
          f"（{'有變更' if before != after else '無變更'}）")
    return 0


def main():
    _utf8_console()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_prompts = sub.add_parser("prompts", help="產出 M3/M6 實際 prompt 檔（不呼叫模型）")
    p_prompts.add_argument("--confirm-stale", action="store_true",
                           help="上游改動會作廢手寫 payload 時確認照做；產物搬到 .tmp/第x章/.trash/ 不直接刪除")
    p_prompts.add_argument("--batch-size", type=int, default=None,
                           help="指定 M3 prompt 批次大小（預設為全不分批，全部合併入單一 prompt 檔）")
    p_check = sub.add_parser("check", help="以 fresh 路徑同套驗證檢查手寫 payload")
    p_check.add_argument(
        "--no-rewrite", action="store_true",
        help="只檢查，不把 organization 的合法 alias 連結機械回寫為全名",
    )
    p_run = sub.add_parser("run", help="跑原版 orchestrator（M5/P3/P4）；缺 payload 即報錯")
    p_run.add_argument("--keep-chapter", action="store_true",
                       help="entry_content 變動後保留手寫 chapter_content，只重生 verse_links")
    p_rerender = sub.add_parser(
        "rerender", help="只從現有 chapter_content.yaml／verse_links.yaml 重新產生章節主檔（維護用）")
    p_rerender.add_argument("--allow-outside", action="store_true",
                            help="經文段或知識節點也會改變時仍照 yaml 寫入")
    p_rerender.add_argument("--organization-file",
                            help="先用這個 markdown 檔取代 chapter_content.yaml 的 organization 再渲染")
    for p in (p_prompts, p_check, p_run, p_rerender):
        p.add_argument("book")
        p.add_argument("chapter", type=int)
    args = parser.parse_args()
    handler = {"prompts": cmd_prompts, "check": cmd_check, "run": cmd_run,
               "rerender": cmd_rerender}[args.command]
    try:
        return handler(args)
    except (OSError, ValueError, yaml.YAMLError, SourceError, ModelError) as exc:
        print(f"❌ {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
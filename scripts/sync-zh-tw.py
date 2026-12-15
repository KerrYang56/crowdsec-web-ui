#!/usr/bin/env python3
"""
同步上游語系檔並自動補齊繁體中文 (zh-tw) 翻譯的腳本。

用途：
1. 以 client/src/locales/en.json 為基準，確保 zh-tw.json 的鍵值集合、順序與佔位符完全一致。
2. 保留 zh-tw.json 既有的翻譯內容（不覆蓋人工校對結果）。
3. 若上游新增鍵值，優先將 zh.json 透過 OpenCC (s2twp) 與台灣資安/網路用語對照表轉換；
   若 zh.json 尚未包含該鍵值，則暫時以 en.json 原文作為回退值。
4. 確保所有 client/src/locales/*.json 皆包含 "languages.zh-tw": "繁體中文"。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from opencc import OpenCC

ROOT_DIR = Path(__file__).resolve().parent.parent
LOCALES_DIR = ROOT_DIR / "client" / "src" / "locales"
EN_PATH = LOCALES_DIR / "en.json"
ZH_PATH = LOCALES_DIR / "zh.json"
ZH_TW_PATH = LOCALES_DIR / "zh-tw.json"

PLACEHOLDER_RE = re.compile(r"\{\{[^{}]+\}\}|\{[a-zA-Z0-9_]+\}")

# 台灣常見網路與資安介面慣用語修正（套用於 OpenCC s2twp 轉換後的結果）
TW_GLOSSARY: list[tuple[str, str]] = [
    ("默認", "預設"),
    ("徽標", "標誌"),
    ("實例", "執行個體"),
    ("組對映", "群組對應"),
    ("對映", "對應"),
    ("操作員組", "操作員群組"),
    ("管理員組", "管理員群組"),
    ("唯讀組", "唯讀群組"),
    ("只讀組", "唯讀群組"),
    ("訪問者", "訪客"),
    ("訪問", "存取"),
    ("提供商", "提供者"),
    ("渠道", "管道"),
    ("當前", "目前"),
    ("暫無", "目前無"),
    ("可選", "選用"),
    ("模板", "範本"),
    ("共享", "共用"),
    ("填充", "填入"),
    ("隨應用打包", "內建於應用程式中"),
    ("身分驗證器應用", "身分驗證器應用程式"),
    ("應用名稱", "應用程式名稱"),
    ("應用中", "應用程式中"),
    ("撤銷", "復原"),
    ("拖動", "拖曳"),
    ("雙擊", "連點兩下"),
    ("閾值", "門檻值"),
    ("載荷", "酬載"),
    ("添加於", "新增於"),
    ("符合到", "符合"),
    ("質詢", "驗證挑戰"),
    ("已透過", "已通過"),
    ("未透過", "未通過"),
    ("檢測", "偵測"),
    ("型別", "類型"),
    ("釋出", "發布"),
    ("合集", "規則集"),
    ("採集", "收集"),
    ("下發", "派發"),
    ("活動決策", "有效決策"),
    ("作用中決策", "有效決策"),
    ("設定檔案", "設定檔"),
    ("線上攔截", "即時攔截"),
    ("圖表粒度", "圖表時間區間"),
    ("配置", "設定"),
    ("日誌", "紀錄"),
    ("刷新", "重新整理"),
    ("加載", "載入"),
    ("登錄", "登入"),
    ("註銷", "登出"),
    ("用戶", "使用者"),
    ("賬號", "帳號"),
    ("賬戶", "帳戶"),
    ("密鑰", "金鑰"),
    ("令牌", "權杖"),
    ("緩存", "快取"),
    ("服務器", "伺服器"),
    ("客戶端", "用戶端"),
    ("接口", "介面"),
    ("請求頭", "請求標頭"),
    ("響應", "回應"),
    ("超時", "逾時"),
    ("異常", "例外"),
    ("報錯", "錯誤"),
    ("觸發器", "觸發條件"),
    ("攔截", "封鎖"),
    ("拉黑", "封鎖"),
    ("解封", "解除封鎖"),
    ("白名單", "允許清單"),
    ("黑名單", "封鎖清單"),
    ("自定義", "自訂"),
    ("搜索", "搜尋"),
    ("過濾", "篩選"),
    ("導出", "匯出"),
    ("導入", "匯入"),
    ("複製到剪貼板", "複製到剪貼簿"),
    ("剪貼板", "剪貼簿"),
    ("儀表盤", "儀表板"),
    ("概覽", "總覽"),
    ("詳情", "詳細資訊"),
    ("設置", "設定"),
    ("首選項", "偏好設定"),
    ("禁用", "停用"),
    ("啟用中", "已啟用"),
    ("在線", "線上"),
    ("離線", "離線"),
    ("實時", "即時"),
    ("支持", "支援"),
    ("創建", "建立"),
    ("刪除", "刪除"),
    ("移除", "移除"),
    ("保存", "儲存"),
    ("取消", "取消"),
    ("確認", "確認"),
    ("提交", "送出"),
    ("重置", "重設"),
    ("複製", "複製"),
    ("粘貼", "貼上"),
    ("窗口", "視窗"),
    ("標籤頁", "分頁"),
    ("鏈接", "連結"),
    ("文件", "檔案"),
    ("目錄", "目錄"),
    ("路徑", "路徑"),
    ("端口", "連接埠"),
    ("域名", "網域"),
    ("主機名", "主機名稱"),
    ("數據庫", "資料庫"),
    ("數據", "資料"),
    ("信息", "資訊"),
    ("消息", "訊息"),
    ("告警", "警報"),
    ("場景", "情境"),
    ("決策", "處置決策"),
    ("機器", "節點"),
    ("保鏢", "Bouncer"),
    ("網絡", "網路"),
    ("帶寬", "頻寬"),
    ("延遲", "延遲"),
    ("進程", "處理程序"),
    ("容器", "容器"),
    ("鏡像", "映像"),
    ("版本號", "版本"),
    ("正則表達式", "正規表示式"),
    ("正則", "正規"),
    ("通配符", "萬用字元"),
    ("大小寫敏感", "區分大小寫"),
    ("升序", "遞增"),
    ("降序", "遞減"),
    ("分頁", "分頁"),
    ("每頁", "每頁"),
    ("條目", "項目"),
    ("記錄", "紀錄"),
    ("圖表", "圖表"),
    ("統計", "統計"),
    ("報告", "報告"),
    ("下載", "下載"),
    ("上傳", "上傳"),
    ("驗證碼", "驗證碼"),
    ("權限", "權限"),
    ("角色", "角色"),
    ("管理員", "管理員"),
    ("只讀", "唯讀"),
    ("可用", "可用"),
    ("不可用", "不可用"),
    ("成功", "成功"),
    ("失敗", "失敗"),
    ("警告", "警告"),
    ("提示", "提示"),
    ("幫助", "說明"),
    ("關於", "關於"),
    ("版本", "版本"),
    ("檢查更新", "檢查更新"),
    ("無數據", "無資料"),
    ("暫無數據", "暫無資料"),
    ("未知", "未知"),
    ("全部", "全部"),
    ("清空", "清除"),
    ("展開", "展開"),
    ("收起", "收合"),
    ("繁體中文", "繁體中文"),
]


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def dump_json(path: Path, data: dict) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def convert_text(cc: OpenCC, text: str) -> str:
    """轉換文字同時保護 {placeholder} 與 {{placeholder}} 不被 OpenCC 改寫。"""
    placeholders: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        idx = len(placeholders)
        placeholders.append(match.group(0))
        return f"__PH_{idx}__"

    stashed = PLACEHOLDER_RE.sub(_stash, text)
    converted = cc.convert(stashed)
    for src, dst in TW_GLOSSARY:
        converted = converted.replace(src, dst)

    for idx, original in enumerate(placeholders):
        converted = converted.replace(f"__PH_{idx}__", original)
    return converted


def sync_tree(
    cc: OpenCC,
    en_node: object,
    zh_node: object,
    existing_node: object,
    stats: dict[str, int],
) -> object:
    """依 en.json 結構遞迴同步 zh-tw.json，保留既有翻譯並補齊新鍵值。"""
    if isinstance(en_node, dict):
        result: dict[str, object] = {}
        zh_dict = zh_node if isinstance(zh_node, dict) else {}
        existing_dict = existing_node if isinstance(existing_node, dict) else {}
        for key, en_val in en_node.items():
            result[key] = sync_tree(
                cc,
                en_val,
                zh_dict.get(key),
                existing_dict.get(key),
                stats,
            )
        return result

    if isinstance(en_node, str):
        if isinstance(existing_node, str) and existing_node != "":
            # 若既有翻譯佔位符完整，直接保留
            if set(PLACEHOLDER_RE.findall(en_node)) == set(
                PLACEHOLDER_RE.findall(existing_node)
            ):
                stats["kept"] += 1
                return existing_node

        source = zh_node if isinstance(zh_node, str) and zh_node != "" else en_node
        translated = convert_text(cc, source) if source is zh_node else en_node
        if set(PLACEHOLDER_RE.findall(en_node)) != set(
            PLACEHOLDER_RE.findall(translated)
        ):
            translated = en_node
            stats["fallback_en"] += 1
        else:
            stats["added"] += 1
        return translated

    return existing_node if existing_node is not None else en_node


def flatten_keys(node: object, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{prefix}.{k}" if prefix else k
            out.update(flatten_keys(v, p))
    elif isinstance(node, str):
        out[prefix] = node
    return out


def ensure_language_label_in_all_locales() -> int:
    """確保所有語系檔的 languages 區段皆包含 zh-tw 選項。"""
    updated_files = 0
    for path in sorted(LOCALES_DIR.glob("*.json")):
        data = load_json(path)
        languages = data.get("languages")
        if not isinstance(languages, dict):
            continue
        if languages.get("zh-tw") == "繁體中文":
            continue

        new_languages: dict[str, object] = {}
        inserted = False
        for k, v in languages.items():
            if k == "zh-tw":
                continue
            new_languages[k] = v
            if k == "zh":
                new_languages["zh-tw"] = "繁體中文"
                inserted = True
        if not inserted:
            new_languages["zh-tw"] = "繁體中文"

        data["languages"] = new_languages
        dump_json(path, data)
        updated_files += 1
    return updated_files


def main() -> int:
    if not EN_PATH.exists() or not ZH_PATH.exists():
        print("找不到 en.json 或 zh.json，請確認執行路徑。", file=sys.stderr)
        return 1

    cc = OpenCC("s2twp")
    en_data = load_json(EN_PATH)
    zh_data = load_json(ZH_PATH)
    existing_data = load_json(ZH_TW_PATH) if ZH_TW_PATH.exists() else {}

    stats = {"kept": 0, "added": 0, "fallback_en": 0}
    synced = sync_tree(cc, en_data, zh_data, existing_data, stats)

    # 確保 zh-tw.json 本身有正確的 languages.zh-tw
    if isinstance(synced, dict) and isinstance(synced.get("languages"), dict):
        synced["languages"]["zh-tw"] = "繁體中文"

    dump_json(ZH_TW_PATH, synced)
    updated_locales = ensure_language_label_in_all_locales()

    # 驗證鍵值與佔位符完整性
    en_flat = flatten_keys(load_json(EN_PATH))
    tw_flat = flatten_keys(load_json(ZH_TW_PATH))
    missing = set(en_flat) - set(tw_flat)
    extra = set(tw_flat) - set(en_flat)
    bad_placeholders = [
        k
        for k in en_flat
        if k in tw_flat
        and set(PLACEHOLDER_RE.findall(en_flat[k]))
        != set(PLACEHOLDER_RE.findall(tw_flat[k]))
    ]

    print(
        f"zh-tw.json 同步完成：總計 {len(tw_flat)} 個鍵值"
        f"（保留 {stats['kept']}、新增/更新 {stats['added']}、英文回退 {stats['fallback_en']}），"
        f"補齊語系標籤檔案數：{updated_locales}"
    )

    if missing or extra or bad_placeholders:
        print(
            f"驗證失敗：missing={len(missing)}, extra={len(extra)}, bad_placeholders={len(bad_placeholders)}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

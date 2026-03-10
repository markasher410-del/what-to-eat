#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════╗
║        今日食单 · Daily Menu Curator                  ║
║        Python 桌面应用 (pywebview)                    ║
║                                                      ║
║  安装依赖:                                            ║
║    pip install pywebview                             ║
║                                                      ║
║  运行:                                                ║
║    python meal_planner.py                            ║
║                                                      ║
║  菜品图片说明:                                        ║
║    自动扫描 images/icrawler/ 下的菜品图片              ║
║    每个菜品文件夹放一张图片即可                         ║
╚══════════════════════════════════════════════════════╝
"""

import webview
import os
import sys
import json
import socket
import mimetypes
import threading
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def normalize_name(name: str) -> str:
    """标准化名称，提升菜名匹配的鲁棒性。"""
    if not name:
        return ""
    remove_chars = " \t\r\n-_()[]{}（）【】·.，,、:：;；\'\""
    table = str.maketrans('', '', remove_chars)
    return name.strip().lower().translate(table)



def scan_local_images(base_dir=None):
    """
    扫描本地图片目录，返回 {菜名: 绝对路径} 字典。
    自动检测脚本同级的 images/icrawler/ 目录。

    说明：
    1. 每个菜品文件夹中只取第一张合法图片；
    2. 图片文件名可以与文件夹名不同，这不会影响加载；
    3. 真正用于匹配的是“文件夹名”和程序里的菜名。
    """
    if base_dir is None:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.join(script_dir, "images", "icrawler")

    image_map = {}
    if not os.path.isdir(base_dir):
        print(f"[提示] 未找到图片目录: {base_dir}")
        return image_map

    ext_set = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
    folder_count = 0
    success_count = 0

    for folder_name in sorted(os.listdir(base_dir)):
        folder_path = os.path.join(base_dir, folder_name)
        if not os.path.isdir(folder_path):
            continue

        folder_count += 1
        image_file = None
        for fname in sorted(os.listdir(folder_path)):
            ext = os.path.splitext(fname)[1].lower()
            if ext in ext_set:
                image_file = os.path.abspath(os.path.join(folder_path, fname))
                break

        if not image_file:
            print(f"  - {folder_name}: 未找到图片文件")
            continue

        try:
            image_map[folder_name] = image_file

            normalized = normalize_name(folder_name)
            if normalized and normalized != folder_name:
                image_map[normalized] = image_file

            success_count += 1
        except Exception as e:
            print(f"  ✗ {folder_name}: {e}")

    print(f"[图片] 共扫描 {folder_count} 个菜品文件夹，成功加载 {success_count} 张本地菜品图片")
    return image_map


def build_image_urls(local_image_paths: dict, port: int) -> dict:
    """将本地绝对路径映射成内置 HTTP 服务 URL，避免 WebView2 屏蔽 file:// 图片。"""
    return {
        key: f"http://127.0.0.1:{port}/img/{quote(key)}"
        for key in local_image_paths
    }


def build_html(local_images: dict) -> str:
    """构建完整 HTML。这里只注入图片路径映射，不再把图片 base64 内嵌进 HTML。"""

    images_json = json.dumps(local_images, ensure_ascii=False)

    return (
        r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>今日食单 · Daily Menu Curator</title>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,700;0,900;1,400&family=DM+Sans:wght@300;400;500;600;700&family=Noto+Serif+SC:wght@400;600;700;900&family=Noto+Sans+SC:wght@300;400;500;700&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
:root{
  --bg:#0c0a09; --surface:#1c1917; --surface2:#292524;
  --border:rgba(255,255,255,0.06); --text:#fafaf9; --text2:#d6d3d1;
  --muted:#78716c; --accent:#ea580c; --accent2:#f97316;
  --fn-display:'Playfair Display','Noto Serif SC',serif;
  --fn-body:'DM Sans','Noto Sans SC',sans-serif;
}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:var(--fn-body);min-height:100vh;overflow-x:hidden}
::-webkit-scrollbar{width:5px}
::-webkit-scrollbar-thumb{background:rgba(255,255,255,0.08);border-radius:3px}

/* BG Effects */
.bg-glow1{position:fixed;top:-100px;right:-100px;width:400px;height:400px;border-radius:50%;background:radial-gradient(circle,rgba(234,88,12,0.08),transparent 60%);pointer-events:none}
.bg-glow2{position:fixed;bottom:-100px;left:-100px;width:350px;height:350px;border-radius:50%;background:radial-gradient(circle,rgba(249,115,22,0.05),transparent 50%);pointer-events:none}
.bg-noise{position:fixed;inset:0;opacity:0.03;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");pointer-events:none}

/* Header */
header{position:sticky;top:0;z-index:100;background:rgba(12,10,9,0.75);backdrop-filter:blur(24px) saturate(1.4);border-bottom:1px solid var(--border)}
.header-inner{max-width:1000px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;justify-content:space-between}
.logo{font-size:24px;font-weight:900;font-family:var(--fn-display);background:linear-gradient(135deg,#ea580c,#f97316,#fbbf24);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.logo-sub{font-size:10px;color:var(--muted);letter-spacing:3px;text-transform:uppercase;margin-left:12px}
nav{display:flex;gap:2px}
nav button{padding:8px 16px;border-radius:8px;border:none;cursor:pointer;font-size:13px;font-family:var(--fn-body);transition:all 0.25s;background:transparent;color:var(--muted)}
nav button.active{background:rgba(234,88,12,0.15);color:#f97316;font-weight:700}
nav button:hover{color:var(--text2)}

/* Main */
main{max-width:1000px;margin:0 auto;padding:28px 24px 60px;position:relative;z-index:1}

/* Animations */
@keyframes fadeSlideUp{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:0.6}}

/* Hero */
.hero{text-align:center;margin-bottom:36px}
.hero-season{font-size:11px;letter-spacing:6px;color:var(--muted);text-transform:uppercase;margin-bottom:8px}
.hero-title{font-size:42px;font-weight:900;font-family:var(--fn-display);background:linear-gradient(135deg,#fafaf9,#d6d3d1);-webkit-background-clip:text;-webkit-text-fill-color:transparent;line-height:1.2;margin-bottom:8px}
.hero-desc{font-size:14px;color:var(--muted);max-width:420px;margin:0 auto 24px;line-height:1.7}
.gen-btn{padding:16px 56px;border-radius:50px;border:none;cursor:pointer;background:linear-gradient(135deg,#ea580c,#dc2626);color:#fff;font-size:16px;font-weight:700;letter-spacing:3px;font-family:var(--fn-display);box-shadow:0 0 40px rgba(234,88,12,0.3);transition:all 0.4s}
.gen-btn:hover{transform:scale(1.05)}
.gen-btn:disabled{background:#44403c;box-shadow:none;cursor:wait;animation:pulse 0.6s infinite}

/* Controls */
.controls-strip{display:flex;gap:12px;margin-bottom:20px;flex-wrap:wrap;justify-content:center;padding:16px 20px;background:var(--surface);border-radius:16px;border:1px solid var(--border)}
.ctrl-label{font-size:11px;color:var(--muted);font-weight:600}
.ctrl-sep{width:1px;background:var(--border);margin:0 4px;align-self:stretch}
.ctrl-group{display:flex;align-items:center;gap:6px}
.cnt-btn{width:22px;height:22px;border-radius:6px;border:1px solid var(--border);background:transparent;color:var(--text2);cursor:pointer;font-size:12px;display:flex;align-items:center;justify-content:center}
.cnt-val{font-size:14px;font-weight:800;color:var(--accent);width:16px;text-align:center}

/* Season & tag buttons */
.pill{padding:5px 14px;border-radius:20px;font-size:12px;cursor:pointer;font-weight:600;font-family:var(--fn-body);transition:all 0.2s;border:1px solid var(--border);background:var(--surface);color:var(--text2)}
.pill.active{border-color:var(--accent);background:rgba(234,88,12,0.15);color:var(--accent)}
.pill.excluded{border-color:#ef4444;background:rgba(239,68,68,0.12);color:#fca5a5;text-decoration:line-through}

/* Hint bar */
.bf-hint{text-align:center;margin-bottom:20px;font-size:11px;color:var(--muted);background:rgba(168,130,240,0.06);border-radius:10px;padding:8px 16px;border:1px solid rgba(168,130,240,0.1)}
.bf-hint .drink{color:#38bdf8;font-weight:600}
.bf-hint .main{color:#f97316;font-weight:600}
.bf-hint .snack{color:#a3e635;font-weight:600}

/* Calorie bar */
.cal-bar-wrap{margin-bottom:28px;padding:16px 20px;background:var(--surface);border-radius:16px;border:1px solid var(--border)}
.cal-bar{height:6px;background:var(--surface2);border-radius:3px;overflow:hidden}
.cal-fill{height:100%;border-radius:3px;transition:width 0.8s cubic-bezier(.4,0,.2,1)}

/* Meal section */
.meal-section{background:var(--surface);border-radius:20px;border:1px solid var(--border);overflow:hidden;margin-bottom:24px;transition:all 0.5s}
.meal-header{padding:16px 24px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);background:linear-gradient(90deg,rgba(234,88,12,0.06),transparent)}
.meal-title{font-size:22px;font-weight:800;font-family:var(--fn-display)}
.meal-en{font-size:10px;letter-spacing:3px;color:var(--muted);text-transform:uppercase;margin-left:10px}
.meal-time{font-size:11px;color:var(--muted)}
.meal-btn{padding:6px 14px;border-radius:8px;cursor:pointer;font-size:12px;font-weight:600;font-family:var(--fn-body);border:1px solid var(--border);background:transparent;color:var(--muted);transition:all 0.2s}
.meal-btn:hover{color:var(--text2);border-color:rgba(234,88,12,0.3)}
.meal-btn.locked{border-color:var(--accent);background:rgba(234,88,12,0.1);color:var(--accent)}
.meal-btn.customized{border-color:#38bdf8;background:rgba(56,189,248,0.12);color:#38bdf8}
.meal-btn:disabled{opacity:0.45;cursor:not-allowed}
.meal-btn:disabled:hover{color:var(--muted);border-color:var(--border)}

/* ======= Dish card — grid with image ======= */
.dishes-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px;padding:20px}
.dish-card{display:flex;flex-direction:column;border-radius:16px;background:var(--surface2);border:1px solid var(--border);cursor:pointer;transition:all 0.35s;animation:fadeSlideUp 0.4s both;overflow:hidden;position:relative}
.dish-card:hover{border-color:rgba(234,88,12,0.4);transform:translateY(-4px);box-shadow:0 12px 32px rgba(0,0,0,0.3)}
.dish-card-img{width:100%;height:160px;overflow:hidden;position:relative;background:linear-gradient(135deg,#292524,#1c1917)}
.dish-card-img img{width:100%;height:100%;object-fit:cover;transition:transform 0.5s}
.dish-card:hover .dish-card-img img{transform:scale(1.08)}
.dish-card-img .emoji-fallback{width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:56px;background:linear-gradient(135deg,#292524,#44403c)}
.dish-card-img .img-overlay{position:absolute;inset:0;background:linear-gradient(transparent 50%,rgba(12,10,9,0.5))}
.dish-card-img .season-tag{position:absolute;top:10px;left:10px;font-size:10px;padding:3px 10px;border-radius:20px;background:rgba(234,88,12,0.9);color:#fff;font-weight:700}
.dish-card-img .fav-btn{position:absolute;top:10px;right:10px;background:rgba(0,0,0,0.45);border:none;cursor:pointer;font-size:18px;border-radius:10px;padding:5px 7px;backdrop-filter:blur(6px);transition:transform 0.2s}
.dish-card-img .fav-btn:hover{transform:scale(1.2)}
.dish-card-body{padding:14px 16px;flex:1;display:flex;flex-direction:column;gap:6px}
.dish-card-body .dish-name{font-size:17px;font-weight:800;font-family:var(--fn-display)}
.dish-card-body .dish-desc{font-size:12px;color:var(--muted);font-style:italic}
.dish-card-body .cat-row{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.dish-card-body .nutri-row{display:flex;gap:10px;margin-top:auto;padding-top:8px;border-top:1px solid var(--border)}
.nutri-chip{font-size:11px;color:var(--muted)}
.nutri-chip strong{font-weight:800;font-family:var(--fn-display)}

.cat-badge{font-size:10px;padding:2px 10px;border-radius:20px;font-weight:600;display:inline-block}
.bf-badge{font-size:10px;padding:2px 8px;border-radius:20px;font-weight:600;display:inline-block}

/* ======= Explore grid ======= */
.explore-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(195px,1fr));gap:14px}
.explore-card{background:var(--surface2);border-radius:16px;border:1px solid var(--border);overflow:hidden;cursor:pointer;transition:all 0.3s}
.explore-card:hover{transform:translateY(-4px);border-color:rgba(234,88,12,0.3);box-shadow:0 8px 24px rgba(0,0,0,0.25)}
.explore-img{height:140px;overflow:hidden;position:relative;background:linear-gradient(135deg,#292524,#1c1917)}
.explore-img img{width:100%;height:100%;object-fit:cover;transition:transform 0.4s}
.explore-card:hover .explore-img img{transform:scale(1.08)}
.explore-tag{position:absolute;top:8px;left:8px;padding:3px 8px;border-radius:6px;font-size:9px;font-weight:700;color:#fff}
.explore-fav{position:absolute;top:8px;right:8px;background:rgba(0,0,0,0.5);border:none;cursor:pointer;font-size:16px;border-radius:8px;padding:4px 6px;backdrop-filter:blur(4px)}

/* Week plan */
.week-day{background:var(--surface);border-radius:16px;border:1px solid var(--border);overflow:hidden;margin-bottom:14px}
.week-header{padding:10px 20px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center}
.week-body{padding:12px 20px;display:grid;grid-template-columns:repeat(3,1fr);gap:16px}

/* Stats card */
.stat-card{padding:20px 18px;border-radius:16px;background:var(--surface);border:1px solid var(--border);text-align:center}
.stat-val{font-size:32px;font-weight:900;font-family:var(--fn-display)}

/* Modal */
.modal-overlay{position:fixed;inset:0;z-index:200;background:rgba(0,0,0,0.7);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:20px;animation:fadeSlideUp 0.3s both}
.modal{background:var(--surface);border-radius:24px;max-width:500px;width:100%;overflow:hidden;border:1px solid var(--border)}
.modal-img{height:260px;overflow:hidden;position:relative}
.modal-img img{width:100%;height:100%;object-fit:cover}
.modal-gradient{position:absolute;inset:0;background:linear-gradient(transparent 30%,rgba(28,25,23,0.95))}
.modal-close{position:absolute;top:12px;right:12px;width:32px;height:32px;border-radius:8px;background:rgba(0,0,0,0.5);border:none;color:#fff;cursor:pointer;font-size:16px;backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center}
.modal-body{padding:20px 24px}
.modal-btn{flex:1;padding:10px;border-radius:12px;cursor:pointer;font-weight:600;font-size:13px;font-family:var(--fn-body)}
.modal-btn.primary{border:none;background:linear-gradient(135deg,#ea580c,#dc2626);color:#fff;font-weight:700}
.modal-btn.secondary{border:1px solid var(--border);background:transparent;color:var(--text2)}

/* Section title */
.sec-pre{font-size:10px;letter-spacing:4px;color:var(--muted);text-transform:uppercase;margin-bottom:4px}
.sec-title{font-size:32px;font-weight:900;font-family:var(--fn-display);margin-bottom:4px}
.sec-desc{font-size:13px;color:var(--muted);margin-top:4px}

/* Empty state */
.empty{text-align:center;padding:60px 20px;color:var(--muted)}
.empty-icon{font-size:48px;margin-bottom:12px;opacity:0.3}

/* Chart container */
.chart-wrap{background:var(--surface);border-radius:20px;border:1px solid var(--border);padding:24px;margin-top:28px}
.chart-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:16px}
canvas{max-height:220px}

/* Utility */
.hidden{display:none!important}
.grid-4{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px}
.flex-center{display:flex;align-items:center;justify-content:center}
.flex-wrap{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.mt-4{margin-top:16px}
.mb-4{margin-bottom:16px}
.mb-6{margin-bottom:24px}
.text-right{text-align:right}

/* Image count toast */
.img-toast{position:fixed;bottom:16px;right:16px;background:rgba(234,88,12,0.15);border:1px solid rgba(234,88,12,0.3);color:var(--accent2);font-size:11px;padding:6px 14px;border-radius:20px;z-index:50;font-weight:600;backdrop-filter:blur(8px);transition:opacity 0.5s}
.selector-toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
.selector-search{flex:1;min-width:180px;padding:10px 12px;border-radius:12px;border:1px solid var(--border);background:var(--surface2);color:var(--text);outline:none}
.selector-search:focus{border-color:rgba(234,88,12,0.35);box-shadow:0 0 0 3px rgba(234,88,12,0.08)}
.selector-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px;max-height:420px;overflow:auto;padding-right:4px}
.selector-card{border-radius:16px;background:var(--surface2);border:1px solid var(--border);overflow:hidden;cursor:pointer;transition:all 0.25s}
.selector-card:hover{transform:translateY(-2px);border-color:rgba(234,88,12,0.28)}
.selector-card.selected{border-color:var(--accent);box-shadow:0 0 0 1px rgba(234,88,12,0.28),0 10px 24px rgba(234,88,12,0.12)}
.selector-thumb{height:98px;position:relative;overflow:hidden;background:linear-gradient(135deg,#292524,#1c1917)}
.selector-thumb img{width:100%;height:100%;object-fit:cover}
.selector-check{position:absolute;top:8px;right:8px;width:24px;height:24px;border-radius:999px;background:rgba(0,0,0,0.55);display:flex;align-items:center;justify-content:center;font-size:12px}
.selector-card.selected .selector-check{background:rgba(234,88,12,0.9)}
.selector-body{padding:10px 12px}
.selector-name{font-size:14px;font-weight:800;font-family:var(--fn-display);margin-bottom:4px}
.selector-sub{font-size:11px;color:var(--muted);line-height:1.45;min-height:32px}
.selector-foot{display:flex;justify-content:space-between;gap:8px;font-size:10px;color:var(--muted);margin-top:8px}
.toast-inline{font-size:11px;color:var(--accent2);font-weight:700}
</style>
</head>
<body>
<div class="bg-glow1"></div><div class="bg-glow2"></div><div class="bg-noise"></div>

<header>
  <div class="header-inner">
    <div style="display:flex;align-items:baseline">
      <span class="logo">今天吃点啥</span>
      <span class="logo-sub">Daily Menu Curator</span>
    </div>
    <nav id="nav">
      <button class="active" data-tab="home">今日推荐</button>
      <button data-tab="explore">菜谱库</button>
      <button data-tab="week">周计划</button>
      <button data-tab="stats">数据</button>
    </nav>
  </div>
</header>

<main>
  <div id="tab-home"></div>
  <div id="tab-explore" class="hidden"></div>
  <div id="tab-week" class="hidden"></div>
  <div id="tab-stats" class="hidden"></div>
</main>

<div id="modal-overlay" class="modal-overlay hidden"></div>

<script>
// ─── LOCAL IMAGES (injected by Python at startup) ───
const LOCAL_IMAGES = """
        + images_json
        + r""";
const LOCAL_IMG_COUNT = new Set(Object.values(LOCAL_IMAGES)).size;

const RECIPE_OVERRIDES = {
  "红烧肉": {
    ingredients: ["五花肉", "冰糖", "姜片", "葱段", "料酒", "生抽", "老抽"],
    steps: ["五花肉切块后冷水下锅焯水，撇去浮沫。", "锅中少油炒糖色，下肉块翻匀上色。", "加入姜葱、生抽、老抽和热水，小火慢炖。", "待肉块软糯后大火收汁，汤汁挂亮即可。"],
    tips: "这道菜适合配米饭，收汁时别急，汁亮而不干最好。"
  },
  "宫保鸡丁": {
    ingredients: ["鸡腿肉", "花生米", "黄瓜丁", "干辣椒", "花椒", "生抽", "陈醋"],
    steps: ["鸡肉切丁后加少量盐、生抽和淀粉抓匀。", "先炒香花椒和干辣椒，再下鸡丁滑炒。", "加入配菜和调好的宫保汁，快速翻炒。", "最后撒入花生米，香味出来就出锅。"],
    tips: "花生米最后放，口感才会脆。"
  },
  "可乐鸡翅": {
    ingredients: ["鸡翅中", "可乐", "姜片", "生抽", "料酒"],
    steps: ["鸡翅划口后焯水，去掉多余血沫。", "锅中煎至两面微黄，再放姜片炒香。", "倒入可乐和少量生抽，小火焖煮。", "汤汁浓稠时翻匀收汁，表面发亮即可。"],
    tips: "可乐本身有甜味，盐和糖都别下重手。"
  },
  "糖醋排骨": {
    ingredients: ["猪排骨", "冰糖", "香醋", "生抽", "姜片", "料酒"],
    steps: ["排骨焯水后沥干备用。", "锅里少油炒香排骨，再加入冰糖炒至微微上色。", "加入调好的糖醋汁和热水，小火焖至入味。", "最后收汁，让每块排骨都挂上亮亮的糖醋汁。"],
    tips: "糖和醋的比例控制在酸甜平衡，别让其中一边抢戏。"
  },
  "冬瓜排骨汤": {
    ingredients: ["排骨", "冬瓜", "姜片", "葱段", "盐", "白胡椒"],
    steps: ["排骨先焯水，去腥后冲洗干净。", "锅中加入清水、排骨和姜片，先炖出鲜味。", "排骨软后加入冬瓜继续煮透。", "出锅前加盐和少量白胡椒调味。"],
    tips: "冬瓜不要太早下锅，不然会煮得过软。"
  },
  "鱼香肉丝": {
    ingredients: ["猪里脊", "木耳", "胡萝卜", "青椒", "蒜末", "豆瓣酱", "香醋"],
    steps: ["里脊肉切丝后用淀粉抓匀。", "热锅滑炒肉丝至变色，盛出备用。", "炒香蒜末和少量豆瓣酱，下胡萝卜、木耳和青椒。", "倒入鱼香汁和肉丝，大火快速翻匀。"],
    tips: "鱼香味里不一定有鱼，怪可爱的中式命名学。"
  }
};

function uniq(arr){
  return [...new Set(arr.filter(Boolean))];
}

function humanTime(mins){
  if(mins === 0) return "可即食 / 无需额外烹饪";
  if(mins < 60) return `${mins} 分钟`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return m ? `${h} 小时 ${m} 分钟` : `${h} 小时`;
}

function inferTechnique(name){
  const pairs = [
    ["红烧", "红烧"], ["清蒸", "清蒸"], ["凉拌", "凉拌"], ["炖", "炖煮"],
    ["汤", "煲汤"], ["粥", "熬粥"], ["炒", "快炒"], ["煎", "香煎"],
    ["焖", "焖烧"], ["蒸", "清蒸"], ["炸", "油炸 / 干香"], ["拌", "拌制"]
  ];
  for(const [k,v] of pairs){ if(name.includes(k)) return v; }
  return "家常烹调";
}

function guessIngredients(dish){
  const n = dish.name;
  const items = [];

  const mainRules = [
    ["五花", ["五花肉"]],
    ["鸡翅", ["鸡翅中"]],
    ["鸡丁", ["鸡腿肉"]],
    ["鸡", ["鸡肉"]],
    ["牛腩", ["牛腩"]],
    ["牛肉", ["牛肉"]],
    ["羊肉", ["羊肉"]],
    ["排骨", ["排骨"]],
    ["肉丝", ["里脊肉"]],
    ["肉", ["猪肉"]],
    ["鲈鱼", ["鲈鱼"]],
    ["鱼", ["鲜鱼"]],
    ["虾", ["鲜虾"]],
    ["鸭", ["鸭肉"]],
    ["豆腐", ["豆腐"]],
    ["鸡蛋", ["鸡蛋"]],
    ["蛋", ["鸡蛋"]],
    ["木耳", ["木耳"]],
    ["西兰花", ["西兰花"]],
    ["土豆", ["土豆"]],
    ["茄子", ["茄子"]],
    ["黄瓜", ["黄瓜"]],
    ["生菜", ["生菜"]],
    ["青椒", ["青椒"]],
    ["包菜", ["包菜"]],
    ["山药", ["山药"]],
    ["番茄", ["番茄"]],
    ["紫菜", ["紫菜"]],
    ["玉米", ["玉米"]],
    ["菌菇", ["菌菇"]],
    ["香菇", ["香菇"]],
    ["米粥", ["小米"]],
    ["八宝粥", ["杂粮米"]],
    ["南瓜", ["南瓜"]],
    ["豆浆", ["黄豆"]],
    ["面", ["面条"]],
    ["饭", ["米饭"]],
    ["饺", ["饺子皮 / 饺子馅"]],
    ["包子", ["面粉", "肉馅"]],
    ["烧麦", ["糯米", "肉馅"]],
    ["饼", ["面粉"]]
  ];

  for(const [kw, vals] of mainRules){
    if(n.includes(kw)) items.push(...vals);
  }

  if(dish.cat === "素菜" && items.length === 0) items.push("时令蔬菜");
  if(dish.cat === "汤羹" && !items.some(x => x.includes("高汤"))) items.push("清水 / 高汤");
  if(dish.cat === "主食" && !items.some(x => x.includes("主食"))) items.push("主食原料");

  if(n.includes("宫保")) items.push("花生米", "干辣椒", "花椒");
  if(n.includes("鱼香")) items.push("木耳", "胡萝卜", "青椒", "蒜末");
  if(n.includes("回锅")) items.push("郫县豆瓣", "青蒜");
  if(n.includes("可乐")) items.push("可乐", "姜片");
  if(n.includes("水煮")) items.push("豆芽", "干辣椒", "花椒");
  if(n.includes("麻婆")) items.push("豆瓣酱", "蒜末", "花椒末");
  if(n.includes("酸菜")) items.push("酸菜", "泡椒");
  if(n.includes("糖醋")) items.push("香醋", "白糖");
  if(n.includes("蒜蓉")) items.push("蒜末");
  if(n.includes("蒜泥")) items.push("蒜泥");
  if(n.includes("红烧")) items.push("姜片", "葱段", "生抽", "老抽");
  if(n.includes("清蒸")) items.push("姜丝", "葱丝", "蒸鱼豉油");
  if(n.includes("凉拌")) items.push("蒜末", "香醋", "生抽", "辣椒油");
  if(n.includes("煎饼果子")) items.push("薄脆", "酱料", "葱花");
  if(n.includes("胡辣汤")) items.push("胡椒粉", "木耳", "豆腐皮");
  if(dish.tags.includes("辣")) items.push("辣椒");
  if(dish.tags.includes("蛋")) items.push("鸡蛋");
  if(dish.tags.includes("豆制品")) items.push("豆制品");
  if(dish.tags.includes("海鲜")) items.push("鲜味调料");

  items.push("盐");
  return uniq(items).slice(0, 8);
}

function guessSteps(dish){
  const n = dish.name;
  if(RECIPE_OVERRIDES[n]?.steps) return RECIPE_OVERRIDES[n].steps;

  if(n.includes("凉拌") || dish.cat === "凉菜"){
    return [
      "把主料洗净，必要时焯水后迅速放凉，保持脆爽口感。",
      "蒜末、生抽、香醋和少量辣椒油调成拌汁。",
      "将食材与拌汁抓拌均匀，静置 3~5 分钟更入味。"
    ];
  }
  if(n.includes("清蒸")){
    return [
      "主料处理干净后摆盘，表面铺姜丝和葱丝去腥提香。",
      "水开后上锅蒸至刚熟，时间别拖，不然鲜味会跑路。",
      "出锅淋蒸鱼豉油，再浇一勺热油激出香气。"
    ];
  }
  if(n.includes("红烧")){
    return [
      "主料先焯水或煎香，去腥同时定型。",
      "炒香姜葱，加入生抽、老抽和少量糖调出酱色。",
      "加热水焖煮至软烂入味，最后把汤汁收浓。"
    ];
  }
  if(n.includes("汤") || n.includes("炖")){
    return [
      "主料处理后先焯水，汤底会更清爽。",
      "加入清水与姜葱，小火慢炖把鲜味慢慢熬出来。",
      "配菜后下，煮到刚刚好，最后调盐即可。"
    ];
  }
  if(n.includes("粥")){
    return [
      "主料淘洗干净，米类先浸泡 15~20 分钟更容易煮开花。",
      "锅中加足量清水，小火慢熬并适当搅拌防止糊底。",
      "食材软糯后再调味，口感会更顺。"
    ];
  }
  if(n.includes("面")){
    return [
      "先准备好浇头或酱料，面条另外煮熟备用。",
      "锅内快速处理配料，让香味充分释放。",
      "面条拌入酱汁或浇头后趁热食用。"
    ];
  }
  if(n.includes("饺") || n.includes("包") || n.includes("烧麦")){
    return [
      "先调馅，注意让肉馅或菜馅保持适度水分。",
      "面皮包好后整齐排放，避免粘连。",
      "按蒸、煮或煎的方式加热至熟透，趁热口感最佳。"
    ];
  }
  if(n.includes("煎") || n.includes("饼")){
    return [
      "把主料和辅料准备好，调成适合摊制或香煎的状态。",
      "热锅少油，中小火定型后翻面继续加热。",
      "表面金黄后即可出锅，别把它煎成考古文物。"
    ];
  }
  if(n.includes("炒") || n.includes("肉丝") || n.includes("鸡丁")){
    return [
      "主料切成均匀小块或细丝，提前简单腌制更嫩。",
      "热锅热油先爆香辅料，再快速下主料翻炒。",
      "待食材断生后调味，大火翻匀立刻出锅。"
    ];
  }

  return [
    "把主料和辅料处理好，尽量切配均匀。",
    "根据菜品风格先爆香或先焯水，再进行主体烹调。",
    "调味后收尾出锅，让口感和香气保持在线。"
  ];
}

function getRecipeDetail(dish){
  const override = RECIPE_OVERRIDES[dish.name] || {};
  const ingredients = override.ingredients || guessIngredients(dish);
  const steps = override.steps || guessSteps(dish);
  const technique = inferTechnique(dish.name);
  const prepMinutes = Math.max(5, Math.min(20, Math.round((dish.time || 10) * 0.3)));
  const cookMinutes = Math.max(5, dish.time || 10);
  const serving = dish.cat === "早餐" ? "建议 1~2 人份" : "建议 2~3 人份";
  const tips = override.tips || (
    dish.diff >= 3
      ? "这道菜火候和节奏更关键，建议先把所有配料备好再开火。"
      : "属于比较友好的家常做法，准备好食材后就能顺手完成。"
  );
  return {
    ingredients,
    steps,
    technique,
    prepText: `${prepMinutes} 分钟备料 + ${humanTime(cookMinutes)}烹调`,
    serving,
    tips
  };
}

function normalizeDishName(name){
  return (name || "")
    .toLowerCase()
    .replace(/[\s\t\r\n\-_()\[\]{}（）【】·.，,、:：;；'"]/g, "");
}

// ─── Helper: get image src for a dish (local first, empty string if none) ───
function getDishImg(dish){
  return LOCAL_IMAGES[dish.name] || LOCAL_IMAGES[normalizeDishName(dish.name)] || "";
}

// ─── DATA (removed Unsplash URLs — now uses local images) ───
const DISHES = [
  {id:1,name:"红烧肉",cat:"荤菜",emoji:"🥩",desc:"肥瘦相间，入口即化",cal:520,protein:28,fat:38,carb:12,fiber:0,diff:3,time:60,tags:["猪肉"],season:["秋","冬"]},
  {id:2,name:"宫保鸡丁",cat:"荤菜",emoji:"🍗",desc:"香辣酥脆，花生点缀",cal:380,protein:26,fat:18,carb:22,fiber:2,diff:2,time:25,tags:["辣","花生"],season:["四季"]},
  {id:3,name:"糖醋排骨",cat:"荤菜",emoji:"🍖",desc:"酸甜可口，色泽红亮",cal:450,protein:24,fat:26,carb:30,fiber:0,diff:3,time:45,tags:["猪肉"],season:["四季"]},
  {id:4,name:"回锅肉",cat:"荤菜",emoji:"🥓",desc:"川菜经典，肥而不腻",cal:480,protein:22,fat:34,carb:16,fiber:1,diff:2,time:30,tags:["猪肉","辣"],season:["四季"]},
  {id:5,name:"红烧鱼",cat:"荤菜",emoji:"🐟",desc:"鲜嫩入味，汤汁浓郁",cal:320,protein:30,fat:16,carb:14,fiber:0,diff:3,time:40,tags:["海鲜"],season:["四季"]},
  {id:6,name:"可乐鸡翅",cat:"荤菜",emoji:"🍗",desc:"甜香浓郁，嫩滑多汁",cal:390,protein:24,fat:20,carb:28,fiber:0,diff:1,time:35,tags:[],season:["四季"]},
  {id:7,name:"水煮牛肉",cat:"荤菜",emoji:"🥩",desc:"麻辣鲜香，肉片嫩滑",cal:420,protein:32,fat:24,carb:10,fiber:1,diff:3,time:30,tags:["牛肉","辣"],season:["冬"]},
  {id:8,name:"鱼香肉丝",cat:"荤菜",emoji:"🥢",desc:"甜酸辣香，下饭神器",cal:360,protein:20,fat:18,carb:26,fiber:2,diff:2,time:20,tags:["猪肉"],season:["四季"]},
  {id:9,name:"啤酒鸭",cat:"荤菜",emoji:"🦆",desc:"醇香扑鼻，肉质酥烂",cal:440,protein:26,fat:28,carb:18,fiber:0,diff:3,time:60,tags:[],season:["秋","冬"]},
  {id:10,name:"辣子鸡",cat:"荤菜",emoji:"🌶️",desc:"香辣过瘾，外酥里嫩",cal:410,protein:28,fat:22,carb:18,fiber:1,diff:2,time:25,tags:["辣"],season:["四季"]},
  {id:11,name:"京酱肉丝",cat:"荤菜",emoji:"🥟",desc:"酱香浓郁，配豆皮卷",cal:350,protein:22,fat:18,carb:24,fiber:1,diff:2,time:20,tags:["猪肉"],season:["四季"]},
  {id:12,name:"黄焖鸡",cat:"荤菜",emoji:"🍲",desc:"酱香浓郁，软烂入味",cal:400,protein:26,fat:20,carb:22,fiber:1,diff:2,time:40,tags:[],season:["四季"]},
  {id:13,name:"清蒸鲈鱼",cat:"荤菜",emoji:"🐟",desc:"清淡鲜美，原汁原味",cal:220,protein:32,fat:8,carb:4,fiber:0,diff:2,time:20,tags:["海鲜"],season:["春","夏"]},
  {id:14,name:"梅菜扣肉",cat:"荤菜",emoji:"🥩",desc:"咸香软糯，肥而不腻",cal:510,protein:20,fat:38,carb:18,fiber:2,diff:4,time:90,tags:["猪肉"],season:["秋","冬"]},
  {id:15,name:"酸菜鱼",cat:"荤菜",emoji:"🐟",desc:"酸辣开胃，鱼肉嫩滑",cal:340,protein:28,fat:16,carb:18,fiber:2,diff:3,time:35,tags:["海鲜","辣"],season:["四季"]},
  {id:16,name:"麻婆豆腐",cat:"素菜",emoji:"🧈",desc:"麻辣鲜香，嫩滑入味",cal:180,protein:12,fat:10,carb:12,fiber:2,diff:1,time:15,tags:["辣","豆制品"],season:["四季"]},
  {id:17,name:"干煸四季豆",cat:"素菜",emoji:"🫘",desc:"干香酥脆，开胃下饭",cal:150,protein:6,fat:8,carb:14,fiber:4,diff:1,time:15,tags:[],season:["夏","秋"]},
  {id:18,name:"地三鲜",cat:"素菜",emoji:"🍆",desc:"东北名菜，三蔬合一",cal:200,protein:6,fat:12,carb:20,fiber:4,diff:2,time:20,tags:[],season:["夏","秋"]},
  {id:19,name:"蒜蓉西兰花",cat:"素菜",emoji:"🥦",desc:"清淡营养，翠绿爽口",cal:80,protein:6,fat:3,carb:8,fiber:4,diff:1,time:10,tags:[],season:["四季"]},
  {id:20,name:"酸辣土豆丝",cat:"素菜",emoji:"🥔",desc:"酸辣爽脆，家常必备",cal:120,protein:3,fat:5,carb:18,fiber:2,diff:1,time:15,tags:["辣"],season:["四季"]},
  {id:21,name:"虎皮青椒",cat:"素菜",emoji:"🫑",desc:"微辣焦香，简单美味",cal:90,protein:2,fat:5,carb:10,fiber:3,diff:1,time:10,tags:["辣"],season:["夏"]},
  {id:22,name:"手撕包菜",cat:"素菜",emoji:"🥬",desc:"脆嫩爽口，锅气十足",cal:70,protein:3,fat:3,carb:8,fiber:3,diff:1,time:10,tags:[],season:["四季"]},
  {id:23,name:"红烧茄子",cat:"素菜",emoji:"🍆",desc:"软糯入味，酱香浓厚",cal:160,protein:4,fat:10,carb:16,fiber:4,diff:1,time:20,tags:[],season:["夏","秋"]},
  {id:24,name:"蚝油生菜",cat:"素菜",emoji:"🥬",desc:"鲜嫩爽脆，营养简单",cal:60,protein:2,fat:3,carb:6,fiber:2,diff:1,time:8,tags:[],season:["四季"]},
  {id:25,name:"香菇青菜",cat:"素菜",emoji:"🍄",desc:"清新素雅，鲜香可口",cal:75,protein:4,fat:3,carb:8,fiber:3,diff:1,time:10,tags:[],season:["四季"]},
  {id:26,name:"家常豆腐",cat:"素菜",emoji:"🧊",desc:"外焦里嫩，酱汁裹匀",cal:170,protein:12,fat:10,carb:10,fiber:1,diff:1,time:15,tags:["豆制品"],season:["四季"]},
  {id:27,name:"凉拌黄瓜",cat:"凉菜",emoji:"🥒",desc:"清凉爽口，开胃小菜",cal:40,protein:1,fat:2,carb:4,fiber:1,diff:1,time:5,tags:[],season:["夏"]},
  {id:28,name:"清炒山药",cat:"素菜",emoji:"🥕",desc:"脆嫩清甜，健脾养胃",cal:100,protein:3,fat:2,carb:20,fiber:2,diff:1,time:12,tags:[],season:["秋","冬"]},
  {id:29,name:"白灼虾",cat:"荤菜",emoji:"🦐",desc:"鲜甜弹牙，原味至上",cal:200,protein:30,fat:4,carb:2,fiber:0,diff:1,time:10,tags:["海鲜"],season:["四季"]},
  {id:30,name:"番茄炒蛋",cat:"素菜",emoji:"🍳",desc:"酸甜软嫩，国民家常",cal:180,protein:12,fat:10,carb:12,fiber:1,diff:1,time:10,tags:["蛋"],season:["四季"]},
  {id:31,name:"紫菜蛋花汤",cat:"汤羹",emoji:"🥣",desc:"清淡鲜美，简单快手",cal:60,protein:4,fat:2,carb:6,fiber:1,diff:1,time:8,tags:["蛋","海鲜"],season:["四季"]},
  {id:32,name:"番茄鸡蛋汤",cat:"汤羹",emoji:"🍅",desc:"酸甜暖胃，百搭佳品",cal:80,protein:6,fat:3,carb:10,fiber:1,diff:1,time:15,tags:["蛋"],season:["四季"]},
  {id:33,name:"冬瓜排骨汤",cat:"汤羹",emoji:"🍲",desc:"清热消暑，鲜美营养",cal:150,protein:14,fat:6,carb:10,fiber:2,diff:2,time:60,tags:["猪肉"],season:["夏"]},
  {id:34,name:"玉米排骨汤",cat:"汤羹",emoji:"🌽",desc:"甘甜醇厚，老少皆宜",cal:170,protein:14,fat:7,carb:16,fiber:2,diff:2,time:50,tags:["猪肉"],season:["秋","冬"]},
  {id:35,name:"酸辣汤",cat:"汤羹",emoji:"🥣",desc:"酸辣开胃，暖身暖胃",cal:110,protein:8,fat:4,carb:12,fiber:1,diff:2,time:20,tags:["辣"],season:["冬"]},
  {id:36,name:"菌菇汤",cat:"汤羹",emoji:"🍄",desc:"鲜香醇厚，营养丰富",cal:90,protein:6,fat:2,carb:12,fiber:3,diff:1,time:25,tags:[],season:["秋","冬"]},
  {id:37,name:"蛋炒饭",cat:"主食",emoji:"🍚",desc:"粒粒分明，蛋香四溢",cal:350,protein:12,fat:10,carb:52,fiber:1,diff:1,time:10,tags:["蛋"],season:["四季"]},
  {id:38,name:"葱油拌面",cat:"主食",emoji:"🍜",desc:"葱香浓郁，简单幸福",cal:380,protein:10,fat:14,carb:54,fiber:2,diff:1,time:15,tags:[],season:["四季"]},
  {id:39,name:"炸酱面",cat:"主食",emoji:"🍝",desc:"酱香醇厚，北京经典",cal:420,protein:16,fat:16,carb:52,fiber:3,diff:2,time:30,tags:["猪肉"],season:["四季"]},
  {id:40,name:"饺子",cat:"主食",emoji:"🥟",desc:"皮薄馅大，团圆象征",cal:300,protein:14,fat:10,carb:38,fiber:2,diff:3,time:60,tags:["猪肉"],season:["冬"]},
  {id:41,name:"葱花饼",cat:"主食",emoji:"🫓",desc:"外酥内软，层层葱香",cal:280,protein:7,fat:12,carb:36,fiber:1,diff:2,time:25,tags:[],season:["四季"]},
  {id:42,name:"煎饺",cat:"主食",emoji:"🥟",desc:"底部金黄，香脆多汁",cal:320,protein:14,fat:14,carb:34,fiber:1,diff:2,time:20,tags:["猪肉"],season:["四季"]},
  {id:43,name:"皮蛋豆腐",cat:"凉菜",emoji:"🥚",desc:"冰凉爽滑，夏日必备",cal:120,protein:10,fat:7,carb:4,fiber:0,diff:1,time:5,tags:["蛋","豆制品"],season:["夏"]},
  {id:44,name:"凉拌木耳",cat:"凉菜",emoji:"🍄",desc:"脆嫩爽口，酸辣开胃",cal:60,protein:2,fat:3,carb:6,fiber:3,diff:1,time:10,tags:[],season:["夏"]},
  {id:45,name:"口水鸡",cat:"凉菜",emoji:"🍗",desc:"麻辣鲜香，口水直流",cal:280,protein:24,fat:16,carb:8,fiber:1,diff:2,time:30,tags:["辣"],season:["夏"]},
  {id:46,name:"蒜泥白肉",cat:"凉菜",emoji:"🥩",desc:"蒜香浓郁，肥而不腻",cal:320,protein:20,fat:22,carb:8,fiber:0,diff:2,time:25,tags:["猪肉"],season:["夏"]},
  {id:47,name:"小米粥",cat:"早餐",bfType:"饮品",emoji:"🥣",desc:"温润养胃，金黄浓稠",cal:100,protein:3,fat:1,carb:20,fiber:1,diff:1,time:30,tags:[],season:["四季"]},
  {id:48,name:"豆浆",cat:"早餐",bfType:"饮品",emoji:"🥛",desc:"浓香醇厚，营养满分",cal:80,protein:6,fat:3,carb:8,fiber:1,diff:1,time:15,tags:["豆制品"],season:["四季"]},
  {id:61,name:"八宝粥",cat:"早餐",bfType:"饮品",emoji:"🥣",desc:"料足味甜，软糯绵密",cal:140,protein:4,fat:2,carb:28,fiber:3,diff:1,time:40,tags:[],season:["四季"]},
  {id:62,name:"皮蛋瘦肉粥",cat:"早餐",bfType:"饮品",emoji:"🍲",desc:"咸鲜绵滑，广式经典",cal:160,protein:10,fat:4,carb:22,fiber:1,diff:2,time:45,tags:["猪肉","蛋"],season:["四季"]},
  {id:63,name:"南瓜粥",cat:"早餐",bfType:"饮品",emoji:"🎃",desc:"香甜细腻，金色养生",cal:90,protein:2,fat:1,carb:18,fiber:2,diff:1,time:35,tags:[],season:["秋","冬"]},
  {id:75,name:"豆腐脑",cat:"早餐",bfType:"饮品",emoji:"🥣",desc:"滑嫩如玉，咸鲜暖胃",cal:70,protein:5,fat:3,carb:6,fiber:0,diff:1,time:20,tags:["豆制品"],season:["四季"]},
  {id:76,name:"胡辣汤",cat:"早餐",bfType:"饮品",emoji:"🥣",desc:"麻辣醇香，河南名汤",cal:130,protein:6,fat:5,carb:14,fiber:1,diff:2,time:40,tags:["辣","猪肉"],season:["秋","冬"]},
  {id:49,name:"鸡蛋灌饼",cat:"早餐",bfType:"主食",emoji:"🫓",desc:"外脆内软，蛋香扑鼻",cal:300,protein:12,fat:14,carb:32,fiber:1,diff:2,time:15,tags:["蛋"],season:["四季"]},
  {id:50,name:"肉包子",cat:"早餐",bfType:"主食",emoji:"🥟",desc:"皮软馅鲜，热气腾腾",cal:250,protein:12,fat:10,carb:28,fiber:1,diff:3,time:60,tags:["猪肉"],season:["四季"]},
  {id:64,name:"油条",cat:"早餐",bfType:"主食",emoji:"🥖",desc:"外酥里嫩，经典搭粥",cal:270,protein:6,fat:14,carb:32,fiber:1,diff:2,time:15,tags:[],season:["四季"]},
  {id:65,name:"油馍头",cat:"早餐",bfType:"主食",emoji:"🫓",desc:"酥脆蓬松，河南名吃",cal:240,protein:5,fat:12,carb:28,fiber:1,diff:2,time:15,tags:[],season:["四季"]},
  {id:66,name:"煎饼果子",cat:"早餐",bfType:"主食",emoji:"🫓",desc:"酥脆鲜香，天津名早",cal:340,protein:10,fat:16,carb:38,fiber:1,diff:2,time:10,tags:["蛋"],season:["四季"]},
  {id:67,name:"手抓饼",cat:"早餐",bfType:"主食",emoji:"🫓",desc:"层层酥脆，葱香四溢",cal:310,protein:8,fat:16,carb:34,fiber:1,diff:1,time:10,tags:["蛋"],season:["四季"]},
  {id:68,name:"韭菜盒子",cat:"早餐",bfType:"主食",emoji:"🥟",desc:"皮薄馅香，韭香浓郁",cal:280,protein:8,fat:14,carb:30,fiber:2,diff:2,time:25,tags:["蛋"],season:["春"]},
  {id:71,name:"小笼包",cat:"早餐",bfType:"主食",emoji:"🥟",desc:"皮薄汁多，轻咬即破",cal:220,protein:10,fat:8,carb:26,fiber:1,diff:3,time:40,tags:["猪肉"],season:["四季"]},
  {id:73,name:"糯米烧麦",cat:"早餐",bfType:"主食",emoji:"🥟",desc:"糯香弹牙，一口满足",cal:260,protein:8,fat:10,carb:34,fiber:1,diff:3,time:40,tags:["猪肉"],season:["四季"]},
  {id:74,name:"葱花鸡蛋饼",cat:"早餐",bfType:"主食",emoji:"🫓",desc:"葱香蛋嫩，快手早餐",cal:230,protein:10,fat:12,carb:22,fiber:1,diff:1,time:8,tags:["蛋"],season:["四季"]},
  {id:69,name:"爱心煎蛋",cat:"早餐",bfType:"小吃",emoji:"🍳",desc:"金黄溏心，满满爱意",cal:90,protein:7,fat:6,carb:1,fiber:0,diff:1,time:5,tags:["蛋"],season:["四季"]},
  {id:70,name:"茶叶蛋",cat:"早餐",bfType:"小吃",emoji:"🥚",desc:"茶香入味，回味悠长",cal:80,protein:7,fat:5,carb:1,fiber:0,diff:1,time:60,tags:["蛋"],season:["四季"]},
  {id:72,name:"咸鸭蛋",cat:"早餐",bfType:"小吃",emoji:"🥚",desc:"蛋黄流油，咸香绵沙",cal:100,protein:6,fat:7,carb:2,fiber:0,diff:1,time:0,tags:["蛋"],season:["四季"]},
  {id:51,name:"蒜苔炒肉",cat:"荤菜",emoji:"🧄",desc:"蒜香脆嫩，肉片鲜滑",cal:320,protein:20,fat:18,carb:16,fiber:3,diff:1,time:15,tags:["猪肉"],season:["春","夏"]},
  {id:52,name:"大盘鸡",cat:"荤菜",emoji:"🍗",desc:"新疆名菜，鸡肉土豆交融",cal:480,protein:30,fat:22,carb:36,fiber:2,diff:3,time:50,tags:["辣"],season:["秋","冬"]},
  {id:53,name:"蘑菇炒肉",cat:"荤菜",emoji:"🍄",desc:"菌香四溢，滑嫩可口",cal:280,protein:18,fat:14,carb:16,fiber:3,diff:1,time:15,tags:["猪肉"],season:["秋","冬"]},
  {id:54,name:"辣椒炒肉",cat:"荤菜",emoji:"🌶️",desc:"湖南经典，椒香肉嫩",cal:340,protein:22,fat:20,carb:12,fiber:2,diff:1,time:12,tags:["猪肉","辣"],season:["四季"]},
  {id:55,name:"红烧牛腩",cat:"荤菜",emoji:"🥩",desc:"软烂醇厚，酱香十足",cal:460,protein:34,fat:28,carb:14,fiber:1,diff:3,time:90,tags:["牛肉"],season:["秋","冬"]},
  {id:56,name:"孜然羊肉",cat:"荤菜",emoji:"🐑",desc:"异域飘香，外焦里嫩",cal:400,protein:26,fat:26,carb:10,fiber:1,diff:2,time:20,tags:["辣"],season:["冬"]},
  {id:57,name:"木须肉",cat:"荤菜",emoji:"🥚",desc:"色彩缤纷，鲜香滑嫩",cal:310,protein:18,fat:16,carb:20,fiber:2,diff:2,time:20,tags:["猪肉","蛋"],season:["四季"]},
  {id:58,name:"土豆炖牛肉",cat:"荤菜",emoji:"🥘",desc:"浓郁醇香，绵密软糯",cal:430,protein:30,fat:18,carb:34,fiber:3,diff:2,time:60,tags:["牛肉"],season:["秋","冬"]},
  {id:59,name:"青椒肉丝",cat:"荤菜",emoji:"🫑",desc:"清脆爽口，家常经典",cal:300,protein:20,fat:16,carb:14,fiber:2,diff:1,time:12,tags:["猪肉"],season:["四季"]},
  {id:60,name:"萝卜炖排骨",cat:"汤羹",emoji:"🥣",desc:"清甜滋补，冬日暖汤",cal:220,protein:18,fat:10,carb:14,fiber:2,diff:2,time:70,tags:["猪肉"],season:["秋","冬"]},
];

const MEAL_CFG = {
  breakfast:{label:"早餐",en:"BREAKFAST",icon:"🌅",time:"7:00 – 9:00",cats:["早餐"],count:3},
  lunch:{label:"午餐",en:"LUNCH",icon:"☀️",time:"11:30 – 13:00",cats:["荤菜","素菜","汤羹","主食","凉菜"],count:3},
  dinner:{label:"晚餐",en:"DINNER",icon:"🌙",time:"17:30 – 19:00",cats:["荤菜","素菜","汤羹","凉菜"],count:3},
};
const CAT_ACCENT={"荤菜":"#ef4444","素菜":"#22c55e","汤羹":"#eab308","主食":"#f97316","凉菜":"#06b6d4","早餐":"#a855f7"};
const BF_ACCENT={"饮品":"#38bdf8","主食":"#f97316","小吃":"#a3e635"};
const BF_LABEL={"饮品":"🥤 饮品","主食":"🍞 主食","小吃":"🥜 小吃"};
const TAG_OPTIONS=["辣","海鲜","猪肉","牛肉","蛋","花生","豆制品"];
const SEASON_INFO=[{key:"春",en:"SPRING",icon:"🌸",accent:"#a3e635"},{key:"夏",en:"SUMMER",icon:"☀️",accent:"#38bdf8"},{key:"秋",en:"AUTUMN",icon:"🍂",accent:"#f59e0b"},{key:"冬",en:"WINTER",icon:"❄️",accent:"#c084fc"}];
const DAY_NAMES=["MON 周一","TUE 周二","WED 周三","THU 周四","FRI 周五","SAT 周六","SUN 周日"];

// ─── STATE ───
let state = {
  tab: "home",
  meals: {breakfast:[],lunch:[],dinner:[]},
  mealCounts: {breakfast:3,lunch:3,dinner:3},
  locked: {breakfast:false,lunch:false,dinner:false},
  customized: {breakfast:false,lunch:false,dinner:false},
  excludeTags: [],
  seasonFilter: "auto",
  favorites: [],
  history: [],
  calBudget: 1800,
  weekPlan: null,
};

let pickerState = {
  mealType: null,
  selectedIds: [],
  search: "",
};

function getCurrentSeason(){
  const m=new Date().getMonth();
  if(m>=2&&m<=4)return"春";if(m>=5&&m<=7)return"夏";if(m>=8&&m<=10)return"秋";return"冬";
}
function getActiveSeason(){return state.seasonFilter==="auto"?getCurrentSeason():state.seasonFilter;}
function pick(arr,n){return[...arr].sort(()=>Math.random()-0.5).slice(0,n);}
function cloneMealsMap(mealMap){const out={};for(const k of Object.keys(MEAL_CFG))out[k]=(mealMap[k]||[]).slice();return out;}

function getPool(cats){
  const s=getActiveSeason();
  return DISHES.filter(d=>{
    if(!cats.includes(d.cat))return false;
    if(state.excludeTags.length&&d.tags.some(t=>state.excludeTags.includes(t)))return false;
    if(s&&!d.season.includes("四季")&&!d.season.includes(s))return false;
    return true;
  });
}

function genMeal(type){
  const pool=getPool(MEAL_CFG[type].cats);
  const count=state.mealCounts[type];
  if(type==="breakfast"){
    const drinks=pool.filter(d=>d.bfType==="饮品");
    const mains=pool.filter(d=>d.bfType==="主食");
    const snacks=pool.filter(d=>d.bfType==="小吃");
    const result=[];
    if(drinks.length)result.push(...pick(drinks,1));
    const mc=count>=3?Math.min(2,mains.length):Math.min(1,mains.length);
    result.push(...pick(mains,mc));
    const rem=count-result.length;
    if(rem>0&&snacks.length)result.push(...pick(snacks,Math.min(rem,snacks.length)));
    if(result.length<count){
      const used=new Set(result.map(r=>r.id));
      const noDrinks=pool.filter(d=>d.bfType!=="饮品"&&!used.has(d.id));
      result.push(...pick(noDrinks,count-result.length));
    }
    return result;
  }
  return pick(pool,count);
}

function genAll(){
  const m={};
  for(const k of Object.keys(MEAL_CFG)){
    m[k]=state.locked[k]?(state.meals[k]||[]).slice():genMeal(k);
  }
  state.meals=m;
  const cal=Object.values(m).flat().reduce((s,d)=>s+d.cal,0);
  state.history=[{date:new Date().toLocaleString("zh-CN"),meals:cloneMealsMap(m),cal},...state.history].slice(0,30);
  render();
}

function showToast(msg){
  const old=document.getElementById("mini-toast");
  if(old)old.remove();
  const t=document.createElement("div");
  t.id="mini-toast";
  t.className="img-toast";
  t.textContent=msg;
  document.body.appendChild(t);
  setTimeout(()=>{t.style.opacity="0";},2200);
  setTimeout(()=>{t.remove();},2700);
}

function toggleLock(type){
  state.locked[type]=!state.locked[type];
  if(state.locked[type] && !(state.meals[type]||[]).length){
    state.meals[type]=genMeal(type);
  }
  render();
}

function rerollMeal(type){
  if(state.locked[type]){
    showToast(`${MEAL_CFG[type].label}已锁定，先解锁再换一批`);
    return;
  }
  state.meals[type]=genMeal(type);
  state.customized[type]=false;
  render();
}

function getMealCandidates(type){
  return getPool(MEAL_CFG[type].cats)
    .slice()
    .sort((a,b)=>{
      const sa=(a.season.includes(getActiveSeason())||a.season.includes("四季"))?1:0;
      const sb=(b.season.includes(getActiveSeason())||b.season.includes("四季"))?1:0;
      if(sb!==sa)return sb-sa;
      return a.cal-b.cal;
    });
}

function openPicker(type){
  const current=(state.meals[type]||[]).map(d=>d.id);
  pickerState.mealType=type;
  pickerState.selectedIds=current.slice(0,state.mealCounts[type]);
  pickerState.search="";
  renderPicker();
}

function togglePickDish(id){
  const idx=pickerState.selectedIds.indexOf(id);
  if(idx>=0){
    pickerState.selectedIds.splice(idx,1);
    renderPicker();
    return;
  }
  const limit=state.mealCounts[pickerState.mealType];
  if(pickerState.selectedIds.length>=limit){
    showToast(`当前最多选择 ${limit} 道`);
    return;
  }
  pickerState.selectedIds.push(id);
  renderPicker();
}

function savePicker(){
  const type=pickerState.mealType;
  if(!type)return;
  if(!pickerState.selectedIds.length){
    showToast("至少选择一道菜再保存");
    return;
  }
  state.meals[type]=pickerState.selectedIds
    .map(id=>DISHES.find(d=>d.id===id))
    .filter(Boolean)
    .slice(0,state.mealCounts[type]);
  state.customized[type]=true;
  state.locked[type]=true;
  closeModal();
  render();
  showToast(`${MEAL_CFG[type].label}已保存为自选，并自动锁定`);
}

function toggleFav(id){
  const idx=state.favorites.findIndex(f=>f.id===id);
  if(idx>=0)state.favorites.splice(idx,1);
  else{const d=DISHES.find(x=>x.id===id);if(d)state.favorites.push(d);}
  render();
}
function isFav(id){return state.favorites.some(f=>f.id===id);}

// ─── Image rendering helpers ───
function imgHtml(dish,size=80){
  const src=getDishImg(dish);
  if(src) return`<div style="width:${size}px;height:${size}px;border-radius:12px;overflow:hidden;flex-shrink:0;background:#292524"><img src="${src}" alt="${dish.name}" style="width:100%;height:100%;object-fit:cover"></div>`;
  return`<div style="width:${size}px;height:${size}px;border-radius:12px;overflow:hidden;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:${size*0.45}px;background:linear-gradient(135deg,#292524,#44403c)">${dish.emoji}</div>`;
}

function cardImgHtml(dish){
  const src=getDishImg(dish);
  if(src) return`<img src="${src}" alt="${dish.name}" loading="lazy" onerror="this.style.display='none';this.parentElement.insertAdjacentHTML('beforeend', '<div class=\'emoji-fallback\'>${dish.emoji}</div>')">`;
  return`<div class="emoji-fallback">${dish.emoji}</div>`;
}

function catBadge(dish){
  const c=CAT_ACCENT[dish.cat]||"#999";
  let h=`<span class="cat-badge" style="border:1px solid ${c}30;color:${c}">${dish.cat}</span>`;
  if(dish.bfType){const bc=BF_ACCENT[dish.bfType];h+=`<span class="bf-badge" style="border:1px solid ${bc}30;color:${bc}">${BF_LABEL[dish.bfType]}</span>`;}
  return h;
}

function stars(n){return"★".repeat(n)+"☆".repeat(4-n);}

// ─── RENDER: HOME ───
function renderHome(){
  const s=getActiveSeason();const si=SEASON_INFO.find(x=>x.key===s)||SEASON_INFO[0];
  const now=new Date();const dateStr=`${now.getMonth()+1}月${now.getDate()}日`;
  const totalCal=Object.values(state.meals).flat().reduce((a,d)=>a+d.cal,0);
  const calPct=state.calBudget>0?Math.min(totalCal/state.calBudget*100,100):0;
  const overBudget=totalCal>state.calBudget;

  let h=`<div class="hero">
    <p class="hero-season">${si.icon} ${si.en} EDITION · ${dateStr}</p>
    <h2 class="hero-title">今日三餐，由你定义</h2>
    <p class="hero-desc">从76道精选家常菜中，智能搭配您的一日三餐<br>支持忌口过滤 · 季节推荐 · 营养分析</p>
    <button class="gen-btn" onclick="genAll()">开始选菜</button>
  </div>`;

  // Controls
  h+=`<div class="controls-strip">
    <div class="ctrl-group"><span class="ctrl-label">热量预算</span>
      <input type="range" min="1200" max="3000" step="100" value="${state.calBudget}" style="width:80px;accent-color:#ea580c" onchange="state.calBudget=+this.value;render()">
      <span style="font-size:13px;font-weight:700;color:var(--accent2);font-family:var(--fn-display);min-width:60px">${state.calBudget} kcal</span>
    </div><div class="ctrl-sep"></div>`;
  for(const[k,v]of Object.entries(MEAL_CFG)){
    h+=`<div class="ctrl-group"><span style="font-size:14px">${v.icon}</span><span class="ctrl-label">${v.label}</span>
      <button class="cnt-btn" onclick="state.mealCounts.${k}=Math.max(1,state.mealCounts.${k}-1);render()">−</button>
      <span class="cnt-val">${state.mealCounts[k]}</span>
      <button class="cnt-btn" onclick="state.mealCounts.${k}=Math.min(5,state.mealCounts.${k}+1);render()">+</button>
    </div>`;
  }
  h+=`<div class="ctrl-sep"></div><div class="ctrl-group"><span class="ctrl-label">时令</span>`;
  h+=`<button class="pill ${state.seasonFilter==="auto"?"active":""}" onclick="state.seasonFilter='auto';render()">自动(${getCurrentSeason()})</button>`;
  for(const si2 of SEASON_INFO) h+=`<button class="pill ${state.seasonFilter===si2.key?"active":""}" onclick="state.seasonFilter='${si2.key}';render()">${si2.icon}</button>`;
  h+=`</div></div>`;

  // Dietary exclusions
  h+=`<div class="flex-wrap mb-4" style="justify-content:center"><span class="ctrl-label">🚫 忌口过滤</span>`;
  for(const tag of TAG_OPTIONS){const ex=state.excludeTags.includes(tag);h+=`<button class="pill ${ex?"excluded":""}" onclick="toggleTag('${tag}')">${tag}</button>`;}
  if(state.excludeTags.length)h+=`<button style="border:none;background:none;color:var(--accent);font-size:11px;cursor:pointer;font-weight:600" onclick="state.excludeTags=[];render()">清除全部</button>`;
  h+=`</div>`;

  h+=`<div class="bf-hint">🌅 早餐智能搭配：自动选取 <span class="drink">1种饮品(粥/豆浆/豆腐脑/胡辣汤等不重复)</span> + <span class="main">1-2种主食</span> + <span class="snack">可选小吃</span></div>`;

  // Calorie bar
  if(totalCal>0){
    h+=`<div class="cal-bar-wrap"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
      <span style="font-size:12px;color:var(--muted);font-weight:600">今日热量摄入</span>
      <span style="font-size:18px;font-weight:900;font-family:var(--fn-display);color:${overBudget?"#ef4444":"#22c55e"}">${totalCal} <span style="font-size:12px;color:var(--muted);font-weight:400">/ ${state.calBudget} kcal</span></span>
    </div><div class="cal-bar"><div class="cal-fill" style="width:${calPct}%;background:${overBudget?"linear-gradient(90deg,#ef4444,#dc2626)":"linear-gradient(90deg,#ea580c,#f97316,#fbbf24)"}"></div></div></div>`;
  }

  // Three meals — GRID CARD layout with images
  for(const[key,cfg]of Object.entries(MEAL_CFG)){
    const isLocked=state.locked[key];
    h+=`<section class="meal-section">
      <div class="meal-header">
        <div><div style="display:flex;align-items:baseline;gap:10px"><span style="font-size:22px">${cfg.icon}</span>
          <h3 class="meal-title">${cfg.label}</h3><span class="meal-en">${cfg.en}</span></div>
          <span class="meal-time">${cfg.time} · ${(state.meals[key]||[]).length}道菜${state.customized[key]?" · 已自选":""}${isLocked?" · 已锁定":""}</span>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end">
          <button class="meal-btn ${isLocked?"locked":""}" onclick="toggleLock('${key}')">${isLocked?"🔒 已锁":"🔓 锁定"}</button>
          <button class="meal-btn ${state.customized[key]?"customized":""}" onclick="openPicker('${key}')">${state.customized[key]?"✨ 已自选":"✨ 自选"}</button>
          <button class="meal-btn" ${isLocked?"disabled":""} onclick="rerollMeal('${key}')">🔄 换一批</button>
        </div>
      </div>`;
    if(state.meals[key]&&state.meals[key].length){
      h+=`<div class="dishes-grid">`;
      state.meals[key].forEach((dish,i)=>{
        h+=`<div class="dish-card" style="animation-delay:${i*0.1}s" onclick="showDetail(${dish.id})">
          <div class="dish-card-img">
            ${cardImgHtml(dish)}
            <div class="img-overlay"></div>
            ${dish.season.includes(s)?'<span class="season-tag">🔥 时令</span>':""}
            <button class="fav-btn" onclick="event.stopPropagation();toggleFav(${dish.id})">${isFav(dish.id)?"❤️":"🤍"}</button>
          </div>
          <div class="dish-card-body">
            <div class="cat-row"><span class="dish-name">${dish.name}</span>${catBadge(dish)}</div>
            <div class="dish-desc">${dish.desc}</div>
            <div class="nutri-row">
              <span class="nutri-chip"><strong style="color:var(--accent)">${dish.cal}</strong> kcal</span>
              <span class="nutri-chip"><strong style="color:#22c55e">${dish.protein}g</strong> 蛋白</span>
              <span class="nutri-chip"><strong style="color:#eab308">${dish.fat}g</strong> 脂肪</span>
              <span class="nutri-chip"><strong style="color:#38bdf8">${dish.carb}g</strong> 碳水</span>
            </div>
          </div>
        </div>`;
      });
      h+=`</div>`;
      const sub=state.meals[key].reduce((a,d)=>a+d.cal,0);
      h+=`<div class="text-right" style="font-size:12px;color:var(--muted);padding:6px 20px 14px">小计 <span style="color:var(--accent);font-weight:700">${sub} kcal</span></div>`;
    }else{
      h+=`<div class="empty"><div class="empty-icon">🍽️</div><p style="font-size:13px">点击「开始选菜」生成推荐</p></div>`;
    }
    h+=`</section>`;
  }

  // Nutrition charts
  if(totalCal>0){
    h+=`<div class="chart-wrap">
      <h3 style="font-size:18px;font-weight:800;font-family:var(--fn-display);margin-bottom:4px">营养概览</h3>
      <p style="font-size:11px;color:var(--muted)">NUTRITION ANALYSIS · 今日三餐营养成分分布</p>
      <div class="chart-grid"><canvas id="radarChart"></canvas><canvas id="barChart"></canvas></div></div>`;
  }
  document.getElementById("tab-home").innerHTML=h;
  if(totalCal>0)setTimeout(renderCharts,50);
}

function renderCharts(){
  const all=Object.values(state.meals).flat();
  if(!all.length)return;
  const rc=document.getElementById("radarChart");const bc=document.getElementById("barChart");
  if(!rc||!bc)return;
  new Chart(rc,{type:"radar",data:{labels:["蛋白质","脂肪","碳水","膳食纤维"],datasets:[{data:[all.reduce((s,d)=>s+d.protein,0),all.reduce((s,d)=>s+d.fat,0),all.reduce((s,d)=>s+d.carb,0),all.reduce((s,d)=>s+d.fiber,0)],backgroundColor:"rgba(234,88,12,0.2)",borderColor:"#ea580c",borderWidth:2,pointBackgroundColor:"#ea580c"}]},options:{responsive:true,plugins:{legend:{display:false}},scales:{r:{grid:{color:"rgba(255,255,255,0.06)"},ticks:{display:false},pointLabels:{color:"#78716c",font:{size:11}}}}}});
  const barData=Object.entries(MEAL_CFG).map(([k,v])=>({label:v.label,cal:(state.meals[k]||[]).reduce((s,d)=>s+d.cal,0)}));
  new Chart(bc,{type:"bar",data:{labels:barData.map(d=>d.label),datasets:[{data:barData.map(d=>d.cal),backgroundColor:["#fbbf24","#ea580c","#6366f1"],borderRadius:6,barThickness:32}]},options:{responsive:true,plugins:{legend:{display:false}},scales:{x:{ticks:{color:"#78716c",font:{size:11}},grid:{display:false}},y:{ticks:{color:"#78716c",font:{size:10}},grid:{color:"rgba(255,255,255,0.04)"}}}}});
}

// ─── RENDER: EXPLORE ───
function renderExplore(){
  const s=getActiveSeason();
  let h=`<p class="sec-pre">RECIPE COLLECTION</p><h2 class="sec-title">菜谱库</h2>
    <p class="sec-desc mb-6">76道精选家常菜 · 点击卡片查看详情 · 点击 ❤️ 收藏</p>`;
  h+=`<div style="display:flex;gap:10px;margin-bottom:20px;flex-wrap:wrap">`;
  for(const si of SEASON_INFO){
    const cnt=DISHES.filter(d=>d.season.includes(si.key)).length;const active=s===si.key;
    h+=`<div style="padding:12px 20px;border-radius:14px;cursor:pointer;min-width:100px;text-align:center;background:${active?si.accent+"15":"var(--surface)"};border:${active?"1.5px solid "+si.accent+"40":"1px solid var(--border)"};transition:all 0.25s" onclick="state.seasonFilter='${si.key}';render()">
      <div style="font-size:22px;margin-bottom:2px">${si.icon}</div>
      <div style="font-size:13px;font-weight:700;color:${active?si.accent:"var(--text2)"}">${si.key}季</div>
      <div style="font-size:10px;color:var(--muted)">${cnt}道时令菜</div></div>`;
  }
  h+=`</div>`;
  const cats=["荤菜","素菜","汤羹","主食","凉菜","早餐"];
  for(const cat of cats){
    const items=DISHES.filter(d=>d.cat===cat);const c=CAT_ACCENT[cat];
    h+=`<div class="mb-6"><div style="display:flex;align-items:baseline;gap:10px;margin-bottom:14px">
      <h3 style="font-size:20px;font-weight:800;font-family:var(--fn-display);color:${c}">${cat}</h3>
      <span style="font-size:11px;color:var(--muted)">${items.length}道</span>
      <div style="flex:1;height:1px;background:var(--border)"></div></div>`;
    if(cat==="早餐"){
      for(const bft of["饮品","主食","小吃"]){
        const sub=items.filter(d=>d.bfType===bft);if(!sub.length)continue;const bc=BF_ACCENT[bft];
        h+=`<div style="margin-bottom:18px"><div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;padding-left:4px">
          <span style="font-size:11px;padding:3px 12px;border-radius:20px;background:${bc}15;color:${bc};font-weight:700;border:1px solid ${bc}25">${BF_LABEL[bft]}</span>
          <span style="font-size:10px;color:var(--muted)">${sub.length}种</span></div><div class="explore-grid">`;
        sub.forEach(d=>{h+=exploreCard(d,s);});h+=`</div></div>`;
      }
    }else{h+=`<div class="explore-grid">`;items.forEach(d=>{h+=exploreCard(d,s);});h+=`</div>`;}
    h+=`</div>`;
  }
  document.getElementById("tab-explore").innerHTML=h;
}

function exploreCard(dish,s){
  const src=getDishImg(dish);
  const imgContent=src?`<img src="${src}" loading="lazy" style="width:100%;height:100%;object-fit:cover" onerror="this.style.display='none';this.parentElement.insertAdjacentHTML('beforeend','<div style=&quot;display:flex;align-items:center;justify-content:center;height:100%;font-size:48px;background:linear-gradient(135deg,#292524,#44403c)&quot;>${dish.emoji}</div>')">`:`<div style="display:flex;align-items:center;justify-content:center;height:100%;font-size:48px;background:linear-gradient(135deg,#292524,#44403c)">${dish.emoji}</div>`;
  return`<div class="explore-card" onclick="showDetail(${dish.id})">
    <div class="explore-img">${imgContent}
      ${dish.season.includes(s)?'<span class="explore-tag" style="background:rgba(234,88,12,0.85)">🔥 时令推荐</span>':""}
      ${dish.bfType?`<span class="explore-tag" style="background:${BF_ACCENT[dish.bfType]}cc;left:${dish.season.includes(s)?"82px":"8px"}">${BF_LABEL[dish.bfType]}</span>`:""}
      <button class="explore-fav" onclick="event.stopPropagation();toggleFav(${dish.id})">${isFav(dish.id)?"❤️":"🤍"}</button>
    </div>
    <div style="padding:12px 14px">
      <div style="font-weight:700;font-size:14px;font-family:var(--fn-display);margin-bottom:4px">${dish.name}</div>
      <p style="font-size:11px;color:var(--muted);margin:0 0 6px;font-style:italic">${dish.desc}</p>
      <div style="display:flex;gap:10px;font-size:10px;color:var(--muted)">
        <span>🔥${dish.cal}kcal</span><span>⏱${dish.time}分</span><span>${stars(dish.diff)}</span></div>
    </div></div>`;
}

// ─── RENDER: WEEK ───
function renderWeek(){
  let h=`<div style="display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px" class="mb-6">
    <div><p class="sec-pre">WEEKLY MEAL PLAN</p><h2 class="sec-title">一周食谱</h2></div>
    <button class="gen-btn" style="padding:12px 28px;font-size:14px;letter-spacing:1px" onclick="genWeek()">✨ 生成本周计划</button></div>`;
  if(state.weekPlan){
    state.weekPlan.forEach((day,i)=>{
      const dayCal=Object.values(day).flat().reduce((s,d)=>s+d.cal,0);const hue=i*45+15;
      h+=`<div class="week-day" style="animation:fadeSlideUp 0.5s ${i*0.08}s both">
        <div class="week-header" style="background:linear-gradient(90deg,hsl(${hue},60%,15%),transparent)">
          <span style="font-size:18px;font-weight:900;font-family:var(--fn-display);color:hsl(${hue},70%,60%)">${DAY_NAMES[i]}</span>
          <span style="font-size:11px;color:var(--muted)">🔥 ${dayCal} kcal</span></div><div class="week-body">`;
      for(const[k,cfg]of Object.entries(MEAL_CFG)){
        h+=`<div><div style="font-size:11px;font-weight:700;color:var(--muted);margin-bottom:6px;letter-spacing:1px">${cfg.icon} ${cfg.label}</div>`;
        day[k].forEach(d=>{
          const src=getDishImg(d);
          const thumb=src?`<img src="${src}" style="width:22px;height:22px;border-radius:5px;object-fit:cover">`:`<span style="font-size:16px">${d.emoji}</span>`;
          h+=`<div style="display:flex;align-items:center;gap:6px;padding:3px 0;font-size:13px">${thumb}<span style="font-weight:600">${d.name}</span></div>`;
        });
        h+=`</div>`;
      }
      h+=`</div></div>`;
    });
  }else{h+=`<div class="empty"><div class="empty-icon">📅</div><p style="font-size:14px">点击按钮生成一周食谱</p></div>`;}
  document.getElementById("tab-week").innerHTML=h;
}

// ─── RENDER: STATS ───
function renderStats(){
  const avgCal=state.history.length?Math.round(state.history.reduce((s,h)=>s+h.cal,0)/state.history.length):"—";
  let h=`<p class="sec-pre">ANALYTICS</p><h2 class="sec-title mb-6">数据统计</h2>
    <div class="grid-4 mb-6">
      <div class="stat-card"><div class="stat-val" style="color:#ea580c">76</div><div style="font-size:12px;font-weight:600;color:var(--text2)">总菜品</div><div style="font-size:10px;color:var(--muted)">道家常菜</div></div>
      <div class="stat-card"><div class="stat-val" style="color:#ef4444">${state.favorites.length}</div><div style="font-size:12px;font-weight:600;color:var(--text2)">收藏</div><div style="font-size:10px;color:var(--muted)">道已收藏</div></div>
      <div class="stat-card"><div class="stat-val" style="color:#f97316">${state.history.length}</div><div style="font-size:12px;font-weight:600;color:var(--text2)">已选餐</div><div style="font-size:10px;color:var(--muted)">次生成</div></div>
      <div class="stat-card"><div class="stat-val" style="color:#eab308">${avgCal}</div><div style="font-size:12px;font-weight:600;color:var(--text2)">平均热量</div><div style="font-size:10px;color:var(--muted)">kcal/日</div></div>
    </div>`;
  if(state.favorites.length){
    h+=`<h3 style="font-size:18px;font-weight:800;font-family:var(--fn-display);margin-bottom:12px">❤️ 我的收藏</h3><div class="explore-grid mb-6">`;
    state.favorites.forEach(d=>{
      h+=`<div style="display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:12px;background:var(--surface);border:1px solid var(--border)">
        ${imgHtml(d,44)}<div><div style="font-weight:700;font-size:13px">${d.name}</div><div style="font-size:10px;color:var(--muted)">${d.cal}kcal · ${d.cat}</div></div></div>`;
    });
    h+=`</div>`;
  }
  h+=`<h3 style="font-size:18px;font-weight:800;font-family:var(--fn-display);margin-bottom:12px">📝 历史记录</h3>`;
  if(state.history.length){
    state.history.forEach(r=>{
      h+=`<div style="padding:14px 18px;border-radius:14px;background:var(--surface);border:1px solid var(--border);margin-bottom:10px">
        <div style="display:flex;justify-content:space-between;margin-bottom:8px">
          <span style="font-size:12px;color:var(--text2)">🕐 ${r.date}</span>
          <span style="font-size:12px;font-weight:700;color:var(--accent)">🔥 ${r.cal} kcal</span></div>
        <div style="display:flex;gap:20px;flex-wrap:wrap">`;
      for(const[k,cfg]of Object.entries(MEAL_CFG)){
        h+=`<div style="font-size:12px;color:var(--muted)"><span style="font-weight:600">${cfg.icon} </span>${(r.meals[k]||[]).map(d=>d.name).join("、")||"—"}</div>`;
      }
      h+=`</div></div>`;
    });
  }else{h+=`<div class="empty">暂无记录</div>`;}
  document.getElementById("tab-stats").innerHTML=h;
}

function renderPicker(){
  const type=pickerState.mealType;
  if(!type)return;
  const cfg=MEAL_CFG[type];
  const limit=state.mealCounts[type];
  const keyword=pickerState.search.trim().toLowerCase();
  const pool=getMealCandidates(type).filter(d=>{
    if(!keyword)return true;
    return d.name.toLowerCase().includes(keyword) || d.desc.toLowerCase().includes(keyword) || d.tags.some(t=>t.toLowerCase().includes(keyword));
  });

  const cards=pool.length?pool.map(d=>{
    const src=getDishImg(d);
    const selected=pickerState.selectedIds.includes(d.id);
    const thumb=src
      ? `<img src="${src}" alt="${d.name}" onerror="this.style.display='none';this.parentElement.insertAdjacentHTML('beforeend','<div style=&quot;display:flex;align-items:center;justify-content:center;height:100%;font-size:42px;background:linear-gradient(135deg,#292524,#44403c)&quot;>${d.emoji}</div>')">`
      : `<div style="display:flex;align-items:center;justify-content:center;height:100%;font-size:42px;background:linear-gradient(135deg,#292524,#44403c)">${d.emoji}</div>`;
    return `<div class="selector-card ${selected?"selected":""}" onclick="togglePickDish(${d.id})">
      <div class="selector-thumb">${thumb}<div class="selector-check">${selected?"✓":"＋"}</div></div>
      <div class="selector-body">
        <div class="selector-name">${d.name}</div>
        <div class="selector-sub">${d.desc}</div>
        <div class="selector-foot"><span>🔥 ${d.cal} kcal</span><span>⏱ ${d.time}分</span></div>
      </div>
    </div>`;
  }).join("") : `<div class="empty" style="grid-column:1/-1"><div class="empty-icon">🥲</div><p style="font-size:13px">没搜到匹配菜品，试试别的关键词</p></div>`;

  const selectedNames=pickerState.selectedIds.map(id=>DISHES.find(d=>d.id===id)?.name).filter(Boolean);
  let h=`<div class="modal" style="max-width:960px">
    <div style="padding:22px 24px 16px;border-bottom:1px solid var(--border);background:linear-gradient(90deg,rgba(234,88,12,0.12),transparent)">
      <div style="display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap">
        <div>
          <div class="sec-pre">CUSTOM PICKER</div>
          <h3 style="font-size:28px;font-weight:900;font-family:var(--fn-display)">${cfg.icon} ${cfg.label}自选</h3>
          <div style="font-size:12px;color:var(--muted);margin-top:6px">当前遵循时令筛选与忌口过滤。已选 <span style="color:var(--accent2);font-weight:800">${pickerState.selectedIds.length}</span> / ${limit} 道，保存后会自动锁定。</div>
        </div>
        <button class="modal-close" onclick="closeModal()">✕</button>
      </div>
    </div>
    <div class="modal-body">
      <div class="selector-toolbar">
        <input class="selector-search" placeholder="搜索菜名、描述或标签，比如 牛肉 / 清淡 / 辣" value="${pickerState.search.replace(/"/g,'&quot;')}" oninput="pickerState.search=this.value;renderPicker()">
        <span class="toast-inline">已选：${selectedNames.length?selectedNames.join('、'):'暂无'}</span>
      </div>
      <div class="selector-grid">${cards}</div>
      <div style="display:flex;gap:10px;justify-content:flex-end;flex-wrap:wrap;margin-top:18px">
        <button class="modal-btn secondary" onclick="pickerState.selectedIds=[];renderPicker()">清空选择</button>
        <button class="modal-btn secondary" onclick="closeModal()">取消</button>
        <button class="modal-btn primary" onclick="savePicker()">保存到${cfg.label}</button>
      </div>
    </div>
  </div>`;

  const overlay=document.getElementById("modal-overlay");
  overlay.innerHTML=h;
  overlay.classList.remove("hidden");
  overlay.onclick=e=>{if(e.target===overlay)closeModal();};
}

// ─── DETAIL MODAL ───

function showDetail(id){
  const dish=DISHES.find(d=>d.id===id);if(!dish)return;
  const c=CAT_ACCENT[dish.cat];
  const src=getDishImg(dish);
  const detail=getRecipeDetail(dish);
  const imgContent=src
    ? `<img src="${src}" style="width:100%;height:100%;object-fit:cover" onerror="this.style.display='none';this.parentElement.insertAdjacentHTML('beforeend','<div style=&quot;width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:80px;background:linear-gradient(135deg,#292524,#44403c)&quot;>${dish.emoji}</div>')">`
    : `<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:80px;background:linear-gradient(135deg,#292524,#44403c)">${dish.emoji}</div>`;

  let h=`<div class="modal" style="max-width:760px">
    <div class="modal-img">${imgContent}
      <div class="modal-gradient"></div>
      <button class="modal-close" onclick="closeModal()">✕</button>
      <div style="position:absolute;bottom:16px;left:20px;right:20px">
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:6px">
          <span style="font-size:10px;padding:3px 10px;border-radius:20px;background:${c}30;color:${c};font-weight:700">${dish.cat}</span>
          ${dish.bfType?`<span style="font-size:10px;padding:3px 10px;border-radius:20px;background:${BF_ACCENT[dish.bfType]}30;color:${BF_ACCENT[dish.bfType]};font-weight:700">${BF_LABEL[dish.bfType]}</span>`:""}
          <span style="font-size:10px;padding:3px 10px;border-radius:20px;background:rgba(255,255,255,.12);color:#fff;font-weight:700">${detail.technique}</span>
        </div>
        <h3 style="font-size:28px;font-weight:900;font-family:var(--fn-display);margin:0;color:#fff">${dish.name}</h3>
        <div style="font-size:12px;color:rgba(255,255,255,0.82);margin-top:6px">${detail.serving} · ${detail.prepText}</div>
      </div>
    </div>
    <div class="modal-body">
      <p style="font-size:14px;color:var(--text2);font-style:italic;margin-bottom:16px;line-height:1.7">「${dish.desc}」</p>

      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:18px">
        <div style="text-align:center"><div style="font-size:20px;font-weight:900;font-family:var(--fn-display);color:var(--accent)">${dish.cal}</div><div style="font-size:9px;color:var(--muted);letter-spacing:1px">热量 KCAL</div></div>
        <div style="text-align:center"><div style="font-size:20px;font-weight:900;font-family:var(--fn-display);color:#22c55e">${dish.protein}</div><div style="font-size:9px;color:var(--muted);letter-spacing:1px">蛋白质 G</div></div>
        <div style="text-align:center"><div style="font-size:20px;font-weight:900;font-family:var(--fn-display);color:#eab308">${dish.fat}</div><div style="font-size:9px;color:var(--muted);letter-spacing:1px">脂肪 G</div></div>
        <div style="text-align:center"><div style="font-size:20px;font-weight:900;font-family:var(--fn-display);color:#38bdf8">${dish.carb}</div><div style="font-size:9px;color:var(--muted);letter-spacing:1px">碳水 G</div></div>
      </div>

      <div style="display:grid;grid-template-columns:1.1fr 1.3fr;gap:16px;margin-bottom:18px">
        <div style="padding:14px 16px;border-radius:16px;background:var(--surface2);border:1px solid var(--border)">
          <div style="font-size:12px;color:var(--accent2);font-weight:700;letter-spacing:1px;margin-bottom:10px">原材料</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${detail.ingredients.map(item=>`<span style="font-size:11px;padding:5px 10px;border-radius:999px;background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text2)">${item}</span>`).join("")}
          </div>
          <div style="display:flex;gap:14px;font-size:12px;color:var(--muted);margin-top:14px;flex-wrap:wrap">
            <span>⏱ 制作时间 <strong style="color:var(--text2)">${humanTime(dish.time)}</strong></span>
            <span>⭐ 难度 <strong style="color:var(--text2)">${stars(dish.diff)}</strong></span>
            <span>🍃 纤维 <strong style="color:var(--text2)">${dish.fiber}g</strong></span>
          </div>
        </div>

        <div style="padding:14px 16px;border-radius:16px;background:var(--surface2);border:1px solid var(--border)">
          <div style="font-size:12px;color:#22c55e;font-weight:700;letter-spacing:1px;margin-bottom:10px">制作方法</div>
          <ol style="padding-left:18px;display:flex;flex-direction:column;gap:8px;color:var(--text2);font-size:13px;line-height:1.65">
            ${detail.steps.map(step=>`<li>${step}</li>`).join("")}
          </ol>
        </div>
      </div>

      <div style="padding:14px 16px;border-radius:16px;background:linear-gradient(135deg,rgba(234,88,12,.10),rgba(249,115,22,.06));border:1px solid rgba(234,88,12,.14);margin-bottom:16px">
        <div style="font-size:12px;color:var(--accent2);font-weight:700;letter-spacing:1px;margin-bottom:8px">小提示</div>
        <div style="font-size:13px;color:var(--text2);line-height:1.7">${detail.tips}</div>
      </div>

      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:16px">
        ${dish.season.map(ss=>{const ssi=SEASON_INFO.find(x=>x.key===ss);return `<span style="font-size:11px;padding:3px 10px;border-radius:20px;background:var(--surface2);color:var(--text2);border:1px solid var(--border)">${ssi?ssi.icon:"🌍"} ${ss==="四季"?"四季皆宜":ss+"季推荐"}</span>`;}).join("")}
        ${dish.tags.map(t=>`<span style="font-size:11px;padding:3px 10px;border-radius:20px;background:rgba(234,88,12,0.1);color:var(--accent2);border:1px solid rgba(234,88,12,0.2)">${t}</span>`).join("")}
      </div>

      <div style="display:flex;gap:10px">
        <button class="modal-btn secondary" onclick="toggleFav(${dish.id});showDetail(${dish.id})">${isFav(dish.id)?"❤️ 取消收藏":"🤍 加入收藏"}</button>
        <button class="modal-btn primary" onclick="closeModal()">关闭</button>
      </div>
    </div>
  </div>`;

  const overlay=document.getElementById("modal-overlay");
  overlay.innerHTML=h;overlay.classList.remove("hidden");
  overlay.onclick=e=>{if(e.target===overlay)closeModal();};
}
function closeModal(){const overlay=document.getElementById("modal-overlay");overlay.classList.add("hidden");overlay.innerHTML="";pickerState.mealType=null;}


function toggleTag(tag){const i=state.excludeTags.indexOf(tag);if(i>=0)state.excludeTags.splice(i,1);else state.excludeTags.push(tag);render();}
function genWeek(){state.weekPlan=[];for(let i=0;i<7;i++){const d={};Object.keys(MEAL_CFG).forEach(k=>d[k]=genMeal(k));state.weekPlan.push(d);}render();}

function switchTab(t){
  state.tab=t;
  document.querySelectorAll("nav button").forEach(b=>{b.classList.toggle("active",b.dataset.tab===t);});
  ["home","explore","week","stats"].forEach(id=>{document.getElementById("tab-"+id).classList.toggle("hidden",id!==t);});
  render();
}
function render(){
  if(state.tab==="home")renderHome();
  else if(state.tab==="explore")renderExplore();
  else if(state.tab==="week")renderWeek();
  else if(state.tab==="stats")renderStats();
}

// Init
document.querySelectorAll("nav button").forEach(b=>{b.addEventListener("click",()=>switchTab(b.dataset.tab));});
render();
if(LOCAL_IMG_COUNT>0){
  const t=document.createElement("div");t.className="img-toast";
  t.textContent="📷 已加载 "+LOCAL_IMG_COUNT+" 张本地菜品图片";
  document.body.appendChild(t);
  setTimeout(()=>{t.style.opacity="0"},4000);
  setTimeout(()=>t.remove(),4500);
}
</script>
</body>
</html>
"""
    )



class LocalAssetRequestHandler(BaseHTTPRequestHandler):
    html_content = ""
    image_map = {}

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path in ("/", "/index.html"):
            data = self.html_content.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path.startswith("/img/"):
            key = unquote(parsed.path[len("/img/"):])
            file_path = self.image_map.get(key)
            if file_path and os.path.isfile(file_path):
                mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
                with open(file_path, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", mime_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(data)
                return

        self.send_response(404)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write("Not Found".encode("utf-8"))

    def log_message(self, format, *args):
        return


def start_local_server(html: str, local_image_paths: dict):
    """启动本地静态资源服务，让 WebView2 通过 http://127.0.0.1 访问页面与图片。"""
    LocalAssetRequestHandler.html_content = html
    LocalAssetRequestHandler.image_map = local_image_paths

    server = ThreadingHTTPServer(("127.0.0.1", 0), LocalAssetRequestHandler)
    port = server.server_address[1]

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def main():
    """启动应用"""
    print("🍳 今日食单 · 正在加载菜品图片...")
    local_image_paths = scan_local_images()

    # 先占用一个本地端口，再把图片 URL 注入前端
    temp_server = ThreadingHTTPServer(("127.0.0.1", 0), LocalAssetRequestHandler)
    port = temp_server.server_address[1]
    temp_server.server_close()

    local_image_urls = build_image_urls(local_image_paths, port)
    html = build_html(local_image_urls)
    print(f"📄 HTML 大小: {len(html) // 1024} KB")

    server = ThreadingHTTPServer(("127.0.0.1", port), LocalAssetRequestHandler)
    LocalAssetRequestHandler.html_content = html
    LocalAssetRequestHandler.image_map = local_image_paths
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        webview.create_window(
            title="今日食单 · Daily Menu Curator",
            url=f"http://127.0.0.1:{port}/",
            width=1050,
            height=780,
            resizable=True,
            min_size=(800, 600),
            background_color="#0c0a09",
            text_select=False,
        )
        webview.start(
            gui="edgechromium" if sys.platform == "win32" else None,
            debug=False,
        )
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()

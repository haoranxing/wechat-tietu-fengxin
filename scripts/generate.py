#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
skill创作者：冯新  VX:fx829999

公众号贴图生图封装：多引擎可选，批量文生图 / 图生图。

支持引擎（--engine）：
  agnes   Agnes AI（AGNES_API_KEY；若已装 agnes-image-gen 会优先复用其脚本）
  openai  OpenAI 兼容接口（OPENAI_API_KEY + 可选 OPENAI_BASE_URL / OPENAI_IMAGE_MODEL）
  custom  自定义 OpenAI 兼容接口（IMAGE_API_ENDPOINT + IMAGE_API_KEY + IMAGE_MODEL）
  auto    自动探测（默认）：按 agnes -> openai -> custom 顺序选首个可用引擎

用法：
  # 自动探测引擎，批量文生图
  python generate.py --prompts-file ./prompts/batch.txt --out ./images

  # 显式指定引擎，图生图（风格参考图）
  python generate.py --prompts-file ./batch.txt --out ./images --engine openai --ref ./style.png

  # 单张
  python generate.py --prompt "..." --out ./images/01.png --engine agnes

  # 查看可用引擎
  python generate.py --list-engines
"""

import argparse
import base64
import json
import os
import subprocess
import sys
import urllib.request

# ---------- 引擎配置（运行时读取环境变量，不写死厂商） ----------

def engine_configs():
    """返回各引擎配置。endpoint / model 在调用时动态读环境变量。"""
    return {
        "agnes": {
            "label": "Agnes AI",
            "endpoint": "https://apihub.agnes-ai.com/v1/images/generations",
            "key_env": "AGNES_API_KEY",
            "model_env": "AGNES_IMAGE_MODEL",
            "default_model": "agnes-image-2.5-flash",
            "default_size": "2K",
            "style": "agnes",  # 用 extra_body 包 image / response_format
        },
        "openai": {
            "label": "OpenAI 兼容接口",
            "endpoint": os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/images/generations",
            "key_env": "OPENAI_API_KEY",
            "model_env": "OPENAI_IMAGE_MODEL",
            "default_model": "gpt-image-1",
            "default_size": "1024x1536",
            "style": "openai",  # 顶层 image / b64_json
        },
        "custom": {
            "label": "自定义图像接口",
            "endpoint": os.environ.get("IMAGE_API_ENDPOINT", ""),
            "key_env": "IMAGE_API_KEY",
            "model_env": "IMAGE_MODEL",
            "default_model": os.environ.get("IMAGE_MODEL", ""),
            "default_size": os.environ.get("IMAGE_SIZE", ""),
            "style": os.environ.get("IMAGE_API_STYLE", "openai"),  # openai | agnes
        },
    }


PROBE_ORDER = ["agnes", "openai", "custom"]


def detect_engine(explicit):
    """auto 模式按 PROBE_ORDER 探测首个可用引擎。"""
    cfgs = engine_configs()
    if explicit and explicit != "auto":
        if explicit not in cfgs:
            raise SystemExit(f"未知引擎：{explicit}。可选：{', '.join(PROBE_ORDER)} / auto")
        return explicit
    for name in PROBE_ORDER:
        cfg = cfgs[name]
        if os.environ.get(cfg["key_env"]):
            return name
    raise SystemExit(
        "未检测到任何生图引擎凭据。请设置以下任一环境变量：\n"
        "  AGNES_API_KEY      -> Agnes AI\n"
        "  OPENAI_API_KEY     -> OpenAI 兼容接口（可选 OPENAI_BASE_URL）\n"
        "  IMAGE_API_ENDPOINT + IMAGE_API_KEY -> 自定义接口\n"
        "或用 --engine 显式指定。"
    )


# ---------- 请求构造 / 响应解析 ----------

def encode_image(path):
    import mimetypes
    ext = os.path.splitext(path)[1].lower()
    mime = {".png": "image/png", ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(
                ext, mimetypes.guess_type(path)[0] or "image/png")
    with open(path, "rb") as f:
        return "data:" + mime + ";base64," + base64.b64encode(f.read()).decode()


def build_payload(cfg, prompt, ref_data, args):
    model = getattr(args, "model", None) or os.environ.get(cfg["model_env"]) or cfg["default_model"]
    body = {"model": model, "prompt": prompt}
    size = getattr(args, "size", None) or cfg["default_size"]
    if size:
        body["size"] = size

    if cfg["style"] == "agnes":
        if getattr(args, "ratio", None):
            body["ratio"] = args.ratio
        extra = {"response_format": "url"}
        if ref_data:
            extra["image"] = [ref_data]
        body["extra_body"] = extra
    else:  # openai style
        body["n"] = 1
        if ref_data:
            raw = ref_data.split(",", 1)[1] if ref_data.startswith("data:") else ref_data
            body["image"] = [raw]
    return body


def extract_image_url(result):
    """兼容 url / b64_json / images 数组等多种返回格式。"""
    data = result.get("data") or result.get("images") or result.get("results")
    if isinstance(data, dict):
        data = [data]
    if not data:
        raise RuntimeError("响应中没有图像数据：" + json.dumps(result, ensure_ascii=False)[:300])
    item = data[0]
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        if item.get("url"):
            return item["url"]
        if item.get("b64_json"):
            return "data:image/png;base64," + item["b64_json"]
        if item.get("image_url"):
            u = item["image_url"]
            return u.get("url") if isinstance(u, dict) else u
    raise RuntimeError("无法解析图像地址：" + json.dumps(item, ensure_ascii=False)[:300])


def save_image(url, out_path):
    if url.startswith("data:"):
        raw = base64.b64decode(url.split(",", 1)[1])
        with open(out_path, "wb") as f:
            f.write(raw)
    else:
        urllib.request.urlretrieve(url, out_path)


def call_api(cfg, api_key, prompt, ref_data, args):
    body = build_payload(cfg, prompt, ref_data, args)
    req = urllib.request.Request(
        cfg["endpoint"],
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=args.timeout) as resp:
        result = json.loads(resp.read().decode("utf-8"))
    return extract_image_url(result)


# ---------- Agnes 脚本复用（可选优化） ----------

def find_agnes_script():
    candidates = [
        os.path.expanduser("~/.workbuddy/skills/agnes-image-gen/scripts/generate_image.py"),
        os.path.expanduser("~/.codebuddy/skills/agnes-image-gen/scripts/generate_image.py"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def call_via_agnes_script(script, prompts, args, ref):
    """复用已安装的 agnes-image-gen 脚本（仅 agnes 引擎、未自定义 endpoint 时）。"""
    for i, prompt in enumerate(prompts, 1):
        out = args.out if (len(prompts) == 1 and not os.path.isdir(args.out)) else \
              os.path.join(args.out, f"image_{i:03d}.png")
        cmd = [sys.executable, script, "--prompt", prompt,
               "--model", args.model or os.environ.get("AGNES_IMAGE_MODEL", "agnes-image-2.5-flash"),
               "--size", args.size or "2K", "--ratio", args.ratio or "3:4",
               "--output", out]
        if ref:
            cmd += ["--image-file", ref]
        if args.api_key:
            cmd += ["--api-key", args.api_key]
        rc = subprocess.call(cmd)
        if rc != 0:
            return rc
    return 0


# ---------- 主流程 ----------

def main():
    ap = argparse.ArgumentParser(description="公众号贴图批量生图（多引擎可选）")
    ap.add_argument("--prompt", help="单条提示词")
    ap.add_argument("--prompts-file", help="批量提示词文件（每行一条）")
    ap.add_argument("--out", help="输出文件（单张）或目录（批量）")
    ap.add_argument("--engine", default="auto",
                    help="生图引擎：agnes / openai / custom / auto（默认 auto，按凭据探测）")
    ap.add_argument("--ref", help="风格参考图（图生图）")
    ap.add_argument("--model", help="覆盖引擎默认模型")
    ap.add_argument("--size", help="覆盖引擎默认尺寸（如 2K / 1024x1536）")
    ap.add_argument("--ratio", help="图像比例（如 3:4，仅 agnes 风格支持）")
    ap.add_argument("--api-key", help="覆盖引擎 API Key（否则读环境变量）")
    ap.add_argument("--timeout", type=int, default=180, help="请求超时秒数")
    ap.add_argument("--list-engines", action="store_true", help="列出引擎及其配置状态")
    args = ap.parse_args()

    cfgs = engine_configs()

    if args.list_engines:
        print("可用生图引擎（--engine 参数）：")
        for name in PROBE_ORDER:
            cfg = cfgs[name]
            key_set = bool(os.environ.get(cfg["key_env"]))
            endpoint_set = bool(cfg["endpoint"])
            status = "可用" if (key_set and endpoint_set) else "未配置"
            print(f"  {name:8s} {cfg['label']:14s} [{status}]  key_env={cfg['key_env']}")
        print("\nauto 模式按 agnes -> openai -> custom 顺序探测首个可用引擎。")
        return 0

    if not args.prompt and not args.prompts_file:
        ap.error("需提供 --prompt 或 --prompts-file（或用 --list-engines 查看引擎）")
    if not args.out:
        ap.error("需提供 --out（单张为文件路径，批量为目录）")

    engine = detect_engine(args.engine)
    cfg = cfgs[engine]
    api_key = args.api_key or os.environ.get(cfg["key_env"])
    if not api_key:
        raise SystemExit(f"引擎 {engine} 缺少 API Key，请设置 {cfg['key_env']} 或用 --api-key 指定。")
    if not cfg["endpoint"]:
        raise SystemExit(f"引擎 {engine} 缺少接口地址，请设置 IMAGE_API_ENDPOINT。")

    if args.prompts_file:
        with open(args.prompts_file, encoding="utf-8") as f:
            prompts = [ln.strip() for ln in f if ln.strip()]
    else:
        prompts = [args.prompt]

    ref_data = encode_image(args.ref) if args.ref else None
    print(f"引擎：{engine}（{cfg['label']}）  模型：{args.model or os.environ.get(cfg['model_env']) or cfg['default_model']}")

    # Agnes 且未自定义参数时，优先复用已装脚本（更稳）
    if engine == "agnes" and not args.model and not args.size and find_agnes_script():
        script = find_agnes_script()
        print(f"复用 agnes-image-gen 脚本：{script}")
        return call_via_agnes_script(script, prompts, args, args.ref)

    if len(prompts) > 1 or os.path.isdir(args.out):
        os.makedirs(args.out, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    ok = 0
    for i, prompt in enumerate(prompts, 1):
        out = args.out if len(prompts) == 1 and not os.path.isdir(args.out) else \
              os.path.join(args.out, f"image_{i:03d}.png")
        try:
            url = call_api(cfg, api_key, prompt, ref_data, args)
            save_image(url, out)
            print(f"[{i}/{len(prompts)}] 已保存：{out}")
            ok += 1
        except Exception as e:
            print(f"[{i}/{len(prompts)}] 失败：{e}", file=sys.stderr)
    print(f"完成：{ok}/{len(prompts)}")
    return 0 if ok == len(prompts) else 1


if __name__ == "__main__":
    sys.exit(main())

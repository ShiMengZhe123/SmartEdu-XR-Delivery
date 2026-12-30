"""Launch the verified local showcase and open its login page."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.accounts.demo import (
    DEMO_ACCOUNTS, SHOWCASE_BUILD, SHOWCASE_BUILD_HEADER, SHOWCASE_DATABASE, SHOWCASE_HEADER,
)

PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"


def read_or_create_password(credentials: Path) -> str:
    if credentials.is_file():
        for line in credentials.read_text(encoding="utf-8").splitlines():
            if line.startswith("统一演示密码="):
                value = line.partition("=")[2].strip()
                if len(value) >= 16:
                    return value
    password = secrets.token_urlsafe(18)
    credentials.write_text(
        "\n".join((
            "SmartEdu XR 本机隔离演示环境",
            "",
            *(f"{label}账号={username}" for username, _, label, _ in DEMO_ACCOUNTS),
            f"统一演示密码={password}",
            "",
        )),
        encoding="utf-8",
    )
    return password


def running_showcase(url: str) -> tuple[str | None, str | None]:
    try:
        with build_opener(ProxyHandler({})).open(Request(url, method="HEAD"), timeout=1) as response:
            return response.headers.get(SHOWCASE_HEADER), response.headers.get(SHOWCASE_BUILD_HEADER)
    except (URLError, TimeoutError, ConnectionError):
        return None, None


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(1)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--review", action="store_true", help="使用独立验收数据库")
    parser.add_argument("--reuse-data", action="store_true", help="沿用已初始化的演示数据")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("端口必须在 1 到 65535 之间。")
    if not PYTHON.is_file():
        raise SystemExit(f"缺少项目 Python：{PYTHON}")

    profile = "final-review" if args.review else "showcase"
    port = args.port
    url = f"http://127.0.0.1:{port}/accounts/login/"
    if port_in_use(port):
        running_profile, running_build = running_showcase(url)
        if running_profile != profile:
            raise SystemExit(f"端口 {port} 已被其他服务占用，请用 --port 指定空闲端口。")
        if running_build != SHOWCASE_BUILD:
            raise SystemExit(f"端口 {port} 上的 SmartEdu 仍在运行旧版，请停止旧服务后重新启动。")
        print(f"演示服务已在运行：{url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    runtime = ROOT / ".runtime" / profile
    media = runtime / "media"
    scratch = ROOT.parent / "SmartEdu-临时测试" / "演示启动" / profile
    media.mkdir(parents=True, exist_ok=True)
    scratch.mkdir(parents=True, exist_ok=True)
    credentials = runtime / "启动账号.txt"
    existing_data = (runtime / SHOWCASE_DATABASE).is_file() and credentials.is_file()
    password = read_or_create_password(credentials)
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.showcase",
        "DJANGO_DB_PATH": str(runtime / SHOWCASE_DATABASE),
        "DJANGO_MEDIA_ROOT": str(media),
        "SMARTEDU_DB_ENGINE": "sqlite",
        "SMARTEDU_BROWSER_DEMO": "1",
        "SMARTEDU_BROWSER_PASSWORD": password,
        "SMARTEDU_SHOWCASE_PROFILE": profile,
        "SMARTEDU_AI_INFERENCE_ENABLED": "1",
        "SMARTEDU_AI_ONLINE_ENABLED": "0",
        "SMARTEDU_ROOM_RECONCILE_SECONDS": "1",
        "TEMP": str(scratch),
        "TMP": str(scratch),
    }
    subprocess.run([str(PYTHON), "manage.py", "migrate", "--noinput"], cwd=ROOT, env=env, check=True)
    if not args.reuse_data or not existing_data:
        print("正在准备本机隔离演示数据。", flush=True)
        for command in (("tools/seed_browser_demo.py",), ("manage.py", "init_role_groups")):
            subprocess.run([str(PYTHON), *command], cwd=ROOT, env=env, check=True)

    with subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", "config.asgi:application", "--host", "127.0.0.1",
         "--port", str(port), "--ws", "websockets", "--no-proxy-headers"],
        cwd=ROOT,
        env=env,
    ) as server:
        try:
            for _ in range(100):
                if server.poll() is not None:
                    return server.returncode or 1
                if running_showcase(url) == (profile, SHOWCASE_BUILD):
                    break
                time.sleep(.2)
            else:
                server.terminate()
                raise SystemExit("演示登录页未能启动，请查看上方错误信息。")
            print(f"演示登录页已就绪：{url}", flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            return server.wait()
        except KeyboardInterrupt:
            server.terminate()
            return 0


if __name__ == "__main__":
    raise SystemExit(main())

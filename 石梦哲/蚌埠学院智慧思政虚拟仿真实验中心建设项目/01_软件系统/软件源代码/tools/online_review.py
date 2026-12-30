"""Initialize the isolated SmartEdu review and serve it on the loopback interface."""

import argparse
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
DELIVERY = PROJECT.parents[1]
HOME = Path(os.getenv("SMARTEDU_REVIEW_DATA_DIR", PROJECT / ".runtime" / "online-review")).resolve()
SESSION = HOME / "private" / "体验账号.json"
ACCOUNT_HANDOFF = HOME / "private" / "给检查老师的体验账号.txt"
VENV = DELIVERY / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if sys.prefix != sys.base_prefix and Path(sys.prefix).resolve().is_relative_to(DELIVERY):
    PYTHON = Path(sys.executable)


def ensure_dependencies():
    requirements = PROJECT / "requirements.txt"
    if not requirements.is_file():
        raise SystemExit(f"找不到依赖清单，请检查仓库是否完整：{requirements}")
    try:
        if not PYTHON.is_file():
            print("正在为项目创建独立 Python 环境…", flush=True)
            subprocess.run([sys.executable, "-m", "venv", VENV], check=True)
        print(f"正在检查并自动安装所需依赖，首次下载需要联网。\n项目解释器：{PYTHON}", flush=True)
        pip = [PYTHON, "-m", "pip", "--disable-pip-version-check", "--no-input", "--require-virtualenv"]
        probe = subprocess.run(
            [*pip, "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        if probe.returncode:
            print("正在为项目虚拟环境补装 pip…", flush=True)
            subprocess.run([PYTHON, "-m", "ensurepip", "--upgrade"], check=True)
        subprocess.run(
            [*pip, "install", "--progress-bar", "off", "-r", requirements],
            cwd=PROJECT, check=True,
        )
    except OSError as error:
        raise SystemExit(f"无法启动项目解释器，请检查 Python 及项目目录权限。\n{error}") from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(
            "依赖准备失败，请根据上方错误检查 Python 3.12、项目目录写入权限及网络连接，"
            "然后重新运行本文件。"
        ) from error
    print("依赖已就绪，正在初始化教学平台…", flush=True)


def write_json(path, value):
    temporary = path.with_suffix(".writing")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def private_details():
    if SESSION.exists():
        return json.loads(SESSION.read_text(encoding="utf-8"))
    SESSION.parent.mkdir(exist_ok=True)
    if os.name != "nt":
        SESSION.parent.chmod(0o700)
    else:
        protect_windows_directory(SESSION.parent)
    sys.path.insert(0, str(PROJECT))
    from apps.accounts.demo import DEMO_ACCOUNTS

    details = {
        "django_key": secrets.token_urlsafe(56),
        "bootstrap_password": secrets.token_urlsafe(32),
        "accounts": {name: {"role": role, "label": label, "password": secrets.token_urlsafe(20)}
                     for name, role, label, _ in DEMO_ACCOUNTS},
    }
    write_json(SESSION, details)
    return details


def protect_windows_directory(directory):
    identity = subprocess.check_output(["whoami.exe", "/user", "/fo", "csv", "/nh"])
    sid = re.search(rb"S-1-[\d-]+", identity).group().decode("ascii")
    subprocess.run([
        "icacls.exe", str(directory), "/inheritance:r", "/grant:r",
        f"*{sid}:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F",
    ], check=True, stdout=subprocess.DEVNULL)


def export_review_accounts(details):
    ACCOUNT_HANDOFF.write_text("\n".join([
        "SmartEdu XR 阶段检查专用账号（请和访问地址分开私发）", "",
        *(f"{info['label']}\n账号 {name}\n密码 {info['password']}\n"
          for name, info in details["accounts"].items() if info["role"] != "editor"),
    ]), encoding="utf-8-sig")


def write_inventory():
    groups = {}
    for folder, suffixes in (
        ("Maya三维模型原件", {".ma", ".mb"}), ("FBX三维模型", {".fbx"}),
        ("GLB三维模型", {".glb"}), ("模型纹理及材质", set()),
    ):
        root = DELIVERY / "02_三维模型" / folder
        files = sorted(path.relative_to(root).as_posix() for path in root.rglob("*")
                       if path.is_file() and path.stat().st_size > 0
                       and (not suffixes or path.suffix.lower() in suffixes))
        if not files:
            raise RuntimeError(f"缺少 {folder}")
        groups[folder] = files
    release = json.loads((DELIVERY / "02_三维模型" / "资产校验及版本.json").read_text(encoding="utf-8"))
    revision = release["revision"]
    write_json(HOME / "模型成果.json", {
        "revision": revision,
        "groups": groups,
        "independent_fbx": sum("中文独立模型" in Path(f).parts for f in groups["FBX三维模型"]),
        "clients": release["clients"],
    })
    return Counter({group: len(files) for group, files in groups.items()})


def environment(host, details):
    inherited = ("SystemRoot", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "USERPROFILE",
                 "APPDATA", "LOCALAPPDATA", "ProgramFiles", "ProgramData", "SYSTEMDRIVE")
    return {
        **{key: os.environ[key] for key in inherited if key in os.environ},
        "DJANGO_SETTINGS_MODULE": "config.settings.online_review",
        "DJANGO_SECRET_KEY": details["django_key"],
        "DJANGO_ALLOWED_HOSTS": host,
        "DJANGO_CSRF_TRUSTED_ORIGINS": f"https://{host}",
        "DJANGO_DB_PATH": str(HOME / "review-browser.sqlite3"),
        "DJANGO_MEDIA_ROOT": str(HOME / "media"),
        "SMARTEDU_REVIEW_HOME": str(HOME),
        "SMARTEDU_REVIEW_DELIVERY": str(DELIVERY),
        "SMARTEDU_DB_ENGINE": "sqlite",
        "SMARTEDU_BROWSER_DEMO": "1",
        "SMARTEDU_BROWSER_PASSWORD": details["bootstrap_password"],
        "SMARTEDU_AI_INFERENCE_ENABLED": "1",
        "SMARTEDU_AI_ONLINE_ENABLED": "0",
        "SMARTEDU_ROOM_RECONCILE_SECONDS": "1",
        "TEMP": str(HOME / "uploads"),
        "TMP": str(HOME / "uploads"),
        "PYTHONUTF8": "1",
        "PYTHONUNBUFFERED": "1",
    }


def django_run(env, log, *args):
    subprocess.run([PYTHON, *args], cwd=PROJECT, env=env, stdout=log,
                   stderr=subprocess.STDOUT, check=True)


def prepare(details, log):
    for folder in ("media", "uploads"):
        (HOME / folder).mkdir(exist_ok=True)
    env = environment("localhost", details)
    django_run(env, log, "manage.py", "check", "--deploy")
    fresh_database = not (HOME / "review-browser.sqlite3").is_file()
    django_run(env, log, "manage.py", "migrate", "--noinput")
    marker = HOME / "数据已初始化"
    if not marker.is_file() or fresh_database:
        django_run(env, log, "tools/seed_browser_demo.py")
        django_run(env, log, "manage.py", "init_role_groups")
        django_run(env, log, "manage.py", "shell", "-c", """
import json
from django.conf import settings
from apps.accounts.models import User
accounts = json.loads((settings.REVIEW_HOME / 'private/体验账号.json').read_text(encoding='utf-8'))['accounts']
for username, details in accounts.items():
    user = User.objects.get(username=username)
    user.set_password(details['password'])
    user.save(update_fields=['password'])
""")
        marker.touch()
    django_run(env, log, "tools/seed_online_review_course.py")


@contextmanager
def deployment_lock():
    with (HOME / "deployment.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", nargs="?", choices=("start", "init"), default="start")
    parser.add_argument("--host", default=os.getenv("SMARTEDU_REVIEW_PUBLIC_HOST", ""),
                        help="公网域名，不含 https://、路径或端口")
    parser.add_argument("--port", default=os.getenv("SMARTEDU_REVIEW_PORT", "8795"), type=int)
    args = parser.parse_args()
    host = args.host.strip().lower()
    if host and not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", host):
        parser.error("请输入完整域名，例如 review.example.org")
    if not 1024 <= args.port <= 65535:
        parser.error("端口须在 1024 至 65535 之间")
    HOME.mkdir(parents=True, exist_ok=True)
    with deployment_lock():
        ensure_dependencies()
        details = private_details()
        with (HOME / "initialize.log").open("ab") as log:
            try:
                prepare(details, log)
            except subprocess.CalledProcessError as error:
                raise SystemExit(f"初始化失败，详细日志：{log.name}") from error
        export_review_accounts(details)
        write_inventory()
        print(f"体验账号文件 {ACCOUNT_HANDOFF}", flush=True)
        if args.action == "init":
            return
        env = environment(host or "127.0.0.1", details)
        if not host:
            env["SMARTEDU_REVIEW_LOOPBACK"] = "1"
        url = f"https://{host}/review/" if host else f"http://127.0.0.1:{args.port}/review/"
        print(f"成果检查入口 {url}", flush=True)
        try:
            subprocess.run([PYTHON, "-m", "uvicorn", "config.asgi:application",
                            "--host", "127.0.0.1", "--port", str(args.port),
                            "--ws", "websockets", "--ws-max-size", "1048576",
                            "--no-proxy-headers"], cwd=PROJECT, env=env, check=True)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

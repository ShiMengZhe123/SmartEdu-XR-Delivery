"""Synchronize final documents and catalogs into the formal delivery folder."""

from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "delivery" / "正式交付" / "SmartEdu-XR-V1.0"


def copy(source: Path, relative_target: str):
    target = DELIVERY / relative_target
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


doc_delivery = DELIVERY / "文档"
for name in (
    "蚌埠学院智慧思政虚拟仿真实验中心建设项目用户手册.docx",
    "蚌埠学院智慧思政虚拟仿真实验中心建设项目用户手册.pdf",
    "用户手册.md",
    "用户手册_初稿.md",
    "交付说明.md",
):
    copy(ROOT / "docs" / "用户手册" / name, f"文档/用户手册/{name}")

for source in (ROOT / "docs" / "招标文件").iterdir():
    if source.is_file():
        copy(source, f"文档/招标文件/{source.name}")

copy(ROOT / "docs" / "安装部署说明.md", "文档/安装部署/安装部署说明.md")
copy(ROOT / "deploy" / "README.md", "文档/安装部署/生产部署说明.md")

for source in (ROOT / "docs" / "验收资料").iterdir():
    if source.is_file():
        copy(source, f"文档/验收资料/{source.name}")

for relative in (
    "模型名称与路径对照表.csv",
    "模型资产清单.json",
    "中文模型验证报告.json",
    "素材库显示名称表.csv",
):
    copy(ROOT / "delivery" / "中文资产交付" / relative, f"资产清单/{relative}")
copy(ROOT / "delivery" / "3d" / "catalog.json", "资产清单/场景目录.json")

copy(
    ROOT / "delivery" / "windows-client" / "SmartEdu-XR-Windows-1.0.0-win-x64.zip",
    "Windows客户端/SmartEdu-XR-Windows-1.0.0-win-x64.zip",
)
for name in (
    "final-public-1440.png",
    "final-teacher-1440.png",
    "final-student-390.png",
    "final-digital-human-1440.png",
    "ai-workspace-course-1440.png",
    "digital-human-multiroom-1440.png",
):
    copy(ROOT / "artifacts" / "xr" / name, f"截图/{name}")
print(DELIVERY)

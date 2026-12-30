# Maya 2025 资产生产规范

## 本机运行环境

- Maya：`E:\Maya2025\bin\maya.exe`
- Maya Python：`E:\Maya2025\bin\mayapy.exe`
- Maya Batch：`E:\Maya2025\bin\mayabatch.exe`
- Maya Python 版本：3.11.4
- Maya 版本：2025 / API 20250000

Maya 自带 Python 与 SmartEdu `.venv` 完全分离。不得把 Django 依赖安装到 Maya Python，也不得修改系统 PATH。

## 场景制作约定

- 场景单位使用米，Y 轴向上。
- 对象、材质、灯光、摄像机和交互热点使用稳定英文名称。
- 建筑、展陈、灯光、交互热点分别放入独立组层。
- 源场景保留材质和层级；导出资产不得只保留合并网格。
- 交互热点使用 `HOTSPOT_` 前缀，碰撞代理使用 `COL_` 前缀。
- FBX 和 GLB 必须记录源场景提交、SHA-256、对象数量和引擎加载结果。
- 渲染图必须由 Maya 实际生成；不得用网页截图替代场景渲染。

## 建模执行

```powershell
& 'E:\Maya2025\bin\mayapy.exe' .\assets3d\maya\scripts\build_ideological_hall.py
```

脚本会创建原创思政教育虚拟展厅技术原型、保存 `.ma` 源场景、导出 FBX、尝试渲染预览并写入资产清单。glTF/GLB 转换和 Three.js 加载结果另行记录。


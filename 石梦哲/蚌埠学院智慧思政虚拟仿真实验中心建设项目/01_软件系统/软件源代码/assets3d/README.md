# SmartEdu XR 三维资产工程

本目录保存由 Autodesk Maya 2025 实际制作的正式三维资产，以及可追踪的导出、预览和质量记录。二维网页场景、CSS、SVG 或简单几何体原型不能替代 Maya 源场景。

## 目录

- `maya/scenes/`：可继续编辑的 Maya 源场景。
- `maya/scripts/`：可复用的 Maya Python 建模、检查、渲染和导出工具。
- `maya/models/`、`materials/`、`textures/`：拆分资产与材质贴图。
- `maya/renders/`：真实视口或渲染预览。
- `exports/fbx/`：FBX 运行资产。
- `exports/glb/`：经实际转换和校验的 glTF/GLB 资产。
- `manifests/`：模型与源场景、导出文件、渲染图和许可证的关联记录。
- `tests/`：三维资产结构和引擎加载验证。

## 约束

1. 正式场景必须保留可编辑 Maya 工程。
2. 只使用原创、合法授权或明确许可的模型、贴图和插件。
3. 未经实际引擎加载不得标记为可运行资产。
4. 大型二进制资产应使用 Git LFS 或独立对象存储，普通 Git 只保留清单和审核通过的交付版本。


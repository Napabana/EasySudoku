# AGENTS.md — EasySudoku 项目指南

## 项目概述

EasySudoku 是一个基于 Z3 SMT Solver 的数独逐步推导导师。用户可以拍照上传或手动输入数独题目，系统利用 UNSAT Core 机制逐步推导每个空格的唯一解，并给出人类可读的逻辑解释。

## 技术栈

- **后端**: Python 3.10+, FastAPI, uvicorn, python-multipart
- **SMT 引擎**: z3-solver (Z3 Python API)
- **计算机视觉**: opencv-python, numpy (本地 ONNX 模型推理，无外部 OCR 依赖)
- **前端**: Vue 3、TypeScript、Vite、TailwindCSS 和 vue-i18n
- **部署**: Docker (python:3.12-slim)

## 项目结构

```
EasySudoku/
├── smt_engine.py            # Z3 SMT 核心引擎
├── heuristic_engine.py      # 启发式规则引擎
├── vision.py                # 计算机视觉 + ONNX 数字识别模块
├── main.py                  # FastAPI 后端入口
├── templates/
│   └── index.html           # 前端单页应用
├── models/
│   └── sudoku_chars74k.onnx # Chars74K 训练的 CNN 数字识别模型 (10类: 0-9)
├── requirements.txt         # Python 依赖
├── Dockerfile               # Docker 容器配置
├── run.bat / run.sh         # 一键启动脚本
├── test_phase1.py           # Z3 SAT/UNSAT 基础验证
├── test_phase2.py           # UNSAT Core 逐步推导测试
├── test_phase3.py           # 视觉模块结构验证
└── .gitignore
```

生产前端位于 frontend/；templates/index.html 在显式开启 ALLOW_LEGACY_FRONTEND 时可回退。现行生产测试入口见 .github/workflows/ci.yml。项目阶段状态见 docs/IMPLEMENTATION_STATUS.md。下列目录树展示原型模块。

## 核心架构

### 推导管线 (`smt_engine.py`)

推导按优先级分层，快速规则优先，Z3 作为保底：

1. **L1 Python 预剪枝** — `_build_used_sets()` 构建 row/col/box 的 bitmask 集合，`_precheck_elimination()` 做 O(1) 查表排除同行/同列/同宫冲突，拦截约 60-70% 的 Z3 调用
2. **L2 Hidden Single** (`heuristic_engine.py`) — 某数字在某区域只有唯一空格可填
3. **L3 Naked Pair** (`heuristic_engine.py`) — 两格共享相同两候选数，排除同区域其他格子
4. **L4 SMT UNSAT Core** — `_build_tracked_solver()` 用 `assert_and_track` 给每个约束打标签，`solver.check([assumption])` + `solver.unsat_core()` 提取不可满足核心，`_parse_core_labels()` 转为人类可读解释

入口函数：
- `get_next_logical_step(grid)` — 返回下一步推导 (`row`, `col`, `value`, `explanation`, `updated_grid`)
- `get_cell_candidates(grid, row, col)` — 查询单格候选数及排除原因
- `solve_full(grid)` — 直接完整求解
- `build_solver(grid)` — 构建基础 Z3 solver (用于测试)

### Z3 建模细节

- 变量矩阵：`Int("V_{i}_{j}")` (9x9)
- 约束：`And(V >= 1, V <= 9)` + `Distinct` (行/列/宫各一组)
- 已知值：`V[i][j] == grid[i][j]`
- UNSAT Core 标签格式：
  - `DOMAIN_{i}_{j}` — 值域约束
  - `RULE_ROW_{r}`, `RULE_COL_{c}`, `RULE_BOX_{n}` — 唯一性规则
  - `GIVEN_R{i}_C{j}_V{v}` — 已知数字 (最关键的冲突源)
- 推导方法：对每个空格的每个候选数字，`solver.push()` + `Implies(assumption, V[i][j]==k)` + `solver.check([assumption])`，若 `unsat` 则提取 core

### 数字识别管线 (`vision.py`)

入口函数 `image_to_grid(image_bytes)` → 返回 9x9 二维数组 (0=空)：

**图像预处理阶段：**
1. `_find_puzzle_contour()` — 高斯模糊 + Canny 边缘检测 → 最大四边形轮廓
2. `_warp_perspective()` — 透视变换拉成正方形 (900x900)
3. `_extract_cells()` — 切割 81 格 (带 8px margin 去网格线)
4. `_extract_digit_roi()` — 自适应阈值 → `findContours` → 面积+高度双重过滤 → bounding box 合并 → 白边 padding (8px)

**单字识别阶段 `_recognize_digit()`：**
1. 动态 ROI 提取 + 空格检测 (ROI 为 None 则返回 0)
2. Grayscale + `equalizeHist()`
3. **几何启发式拦截** — OTSU 二值化 → 非零像素 bbox → 若 `bw/bh < 0.45` 直接返回 1 (数字 1 的形态独一无二)
4. **等比例缩放 + 白色填充** — 最长边缩放至 28px 保持宽高比，`copyMakeBorder` 白色填充至 32x32 (value=255，匹配白底训练数据)
5. 归一化 `/255.0` → reshape `(1, 32, 32, 1)` NHWC → ONNX 模型推理
6. 置信度 > 0.20 则返回预测数字，否则返回 0

**模型信息：**
- 文件：`models/sudoku_chars74k.onnx`
- 训练集：Chars74K (自然场景数字)
- 输入：`(1, 32, 32, 1)` float32 NHWC，白底黑字
- 输出：`(1, 10)` softmax (类别 0-9)
- 加载方式：`cv2.dnn.readNetFromONNX()` (懒加载单例)

关键设计：
- 动态轮廓提取替代固定裁剪，避免截断数字笔画
- 几何启发式绕过模型对数字 1 的识别短板
- 等比例缩放消除强制 resize 导致的横向拉伸失真
- 白色填充 (非黑色) 避免填充像素被模型解读为笔画内容

### 历史回退前端 (`templates/index.html`)

- 纯原生 HTML/JS + TailwindCSS CDN，无构建步骤
- 四种来源状态着色：`origin-ocr`(黑)、`origin-user`(蓝)、`origin-derived`(绿)、`origin-given`(灰，锁定)
- 功能按钮：推导下一步 / 获取当前格提示 / 直接求解 / 确认初始盘面 / 清空
- 空格点击选中 → 蓝色内阴影高亮 → 配合提示按钮
- OCR 加载时显示全屏遮罩 + CSS spinner
- 方向键导航网格

## API 接口

| 方法 | 路径 | 请求体 | 返回 |
|------|------|--------|------|
| GET | `/` | — | HTML 页面 |
| POST | `/upload` | FormData (file) | `{grid: 9x9}` |
| POST | `/next-step` | `{grid: 9x9}` | `{row, col, value, explanation, eliminations, updated_grid}` 或 `null` |
| POST | `/hint-cell` | `{grid: 9x9, row, col}` | `{row, col, candidates, eliminations, explanation}` |
| POST | `/solve` | `{grid: 9x9}` | `{solution: 9x9}` 或 `{solution: null}` |

## 运行方式

```bash
# 开发
python -m venv venv && .\venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# Docker
docker build -t easysudoku .
docker run -p 8000:8000 easysudoku
```

## 测试

目录下 sudo 开头的 jpg 是测试图片，`sudo测试图片对应值.txt` 是对应的标准答案。

```bash
python test_phase1.py   # Z3 基础 SAT/UNSAT 验证
python test_phase2.py   # UNSAT Core 逐步推导 (51步完整求解)
python test_phase3.py   # 视觉模块结构验证
```

## 开发约定

- SMT 建模必须使用 Z3，不得用暴力回溯替代
- `assert_and_track` 的标签必须是 `Bool(...)` 类型 (非 `String`)
- `solver.check()` 传入 assumptions 时用 `solver.check([assumption])` (列表形式)
- `build_solver()` 返回 `(solver, V)` 二元组，不是三元组
- OCR 数字 ROI 不使用形态学操作 (腐蚀/膨胀)，用自适应阈值 + 轮廓分析
- `_parse_core_labels` 当 GIVEN 标签超过 4 个时只展示前 3 个 + 汇总计数，避免输出过长
- ONNX 模型输入必须用 NHWC 格式 `(1, 32, 32, 1)`，归一化 `/255.0`，白底黑字
- `copyMakeBorder` 填充值必须为 255 (白色)，黑色填充会导致模型将边框误识别为笔画
- 几何启发式阈值 `bw/bh < 0.45` 用于拦截数字 1，基于实际像素 bbox 而非 ROI 尺寸
- git 提交时不显示 Codex 是 co-author
- 每次迭代更新后，将当前进度写入 `dev_log.md` 日志文件
- `run.bat` 必须使用 CRLF 行尾，Windows CMD 无法解析 LF 行尾的 bat 文件
- `run.bat` 启动前必须检测端口 8000 占用，提供关闭旧进程的交互选项
- Dockerfile 不需要 `g++` 依赖（无 EasyOCR），仅需 `libgl1-mesa-glx` 和 `libglib2.0-0`

## 已知局限与规划

- 数字识别准确率约 97.5% (3 张测试图片 119/122)，剩余错误为模型本身分类能力上限
- 启发式规则仅实现 Hidden Single 和 Naked Pair，复杂局面仍需 Z3 保底
- 未来可扩展：Naked Triple/Quad, Pointing Pair, X-Wing, 推导历史回放, 移动端响应式

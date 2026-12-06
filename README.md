# TestAgent

TestAgent 是一个由大语言模型驱动的测试用例执行工具。它读取 YAML 格式的测试用例，通过 agent 和工具执行步骤，并提供命令行与 Web API 两种运行方式。仓库还包含基于 Vite 和 React 的前端。

## 环境要求

- Python 3.10 或更高版本
- Node.js 与 npm（仅在运行前端时需要）
- 按项目配置可用的模型服务及相关密钥

## 安装

在项目根目录安装 Python 依赖：

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
```

安装前端依赖：

```bash
cd web/frontend
npm install
```

## 运行

### Web 界面和 API

在项目根目录启动后端：

```bash
uvicorn web.backend.app:app --reload
```

另开终端启动前端：

```bash
cd web/frontend
npm run dev
```

在浏览器打开 Vite 输出的本地地址。FastAPI 交互式 API 文档位于 `http://127.0.0.1:8000/docs`。

### 命令行

```bash
python . -f cases.yaml
```

命令行支持 `.yaml` 和 `.yml` 文件。`python . init` 目前是保留的兼容命令，配置初始化逻辑暂未启用。

## 测试用例格式

YAML 顶层必须是非空列表，每个用例是只包含一个用例 ID 的映射，并包含 `title`、`description`、`steps` 和 `expected` 字段。例如：

```yaml
- login_success:
    title: 用户登录成功
    description: 验证用户可使用有效凭据登录
    steps:
      - 打开登录页面
      - 输入有效用户名和密码
      - 点击登录
    expected:
      - 用户进入首页
```

用例中可使用 YAML 锚点，并通过 `&{变量名}` 在字符串中插入锚点值：

```yaml
- login:
    title: 登录
    description: 使用测试账号登录
    steps:
      - 使用账号 &{username} 登录
    expected:
      - 登录成功
```

这里的 `username` 需在 YAML 中定义为锚点，例如 `username: &username test-user`。步骤和预期结果的具体内容由项目的 agent 与工具配置处理。

## REST API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/status` | 查询服务状态 |
| `POST` | `/api/v1/case-runs` | 执行 YAML 测试用例 |

`/api/v1/case-runs` 使用 `multipart/form-data` 上传名为 `file` 的 `.yaml` 或 `.yml` 文件，文件大小上限为 2 MB。成功时返回运行 ID、用例数量和结果；格式错误或执行失败会返回相应 HTTP 错误。执行接口按顺序串行处理运行请求。

## 项目结构

```text
core/       agent、运行时和工具管理
  model/    模型接入
utils/      参数、YAML、配置和浏览器工具
web/        Web 应用
  backend/  FastAPI 后端
    app.py
  frontend/ React + Vite 前端
data/       项目运行所需数据
```

工具服务和 agent 行为由 `core/tool_manager/`、`core/prompts/` 等项目配置定义。运行前请根据本机环境检查其中的服务路径和模型配置。

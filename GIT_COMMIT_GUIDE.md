# 提交到 GitHub 操作步骤

## 前置准备

已为您创建以下文件：

- ✅ `.gitignore` - 排除敏感信息和生成的文件
- ✅ `config_personnel_auth.example.json` - 配置文件示例（不含敏感信息）

## Git 提交步骤

### 1. 初始化 Git 仓库（如果还没有）

```bash
git init
```

### 2. 添加文件到暂存区

```bash
# 添加所有文件（.gitignore 会自动排除敏感文件）
git add .

# 或者单独添加文件
git add .gitignore
git add README.md
git add requirements.txt
git add fix_personnel_auth.py
git add config_personnel_auth.example.json
git add 测试_人员授权凭证修复.ipynb
```

### 3. 提交到本地仓库

```bash
git commit -m "feat: 添加人员授权凭证修复工具

- 支持从HTTP API获取人员数据
- 支持PostgreSQL数据库批量更新
- 提供安全模式（生成SQL）和直接执行模式
- 包含Jupyter Notebook测试版本"
```

### 4. 在 GitHub 上创建新仓库

1. 访问 https://github.com/new
2. 填写仓库名称，例如：`data-fix-tool` 或 `personnel-auth-fix`
3. 选择 Public 或 Private
4. **不要**勾选 "Add a README file"（我们已经有了）
5. 点击 "Create repository"

### 5. 关联远程仓库并推送

GitHub 会给您提供命令，类似：

```bash
# 添加远程仓库
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git

# 推送到 GitHub
git branch -M main
git push -u origin main
```

## 重要提示

### 🔒 敏感信息已被保护

以下文件已被 `.gitignore` 排除，**不会**被提交到 GitHub：

- `config_personnel_auth.json` - 包含真实的数据库密码和 Access-Token
- `*.sql` - 生成的 SQL 文件
- `.venv/` - 虚拟环境

### 📝 使用配置文件

其他人克隆仓库后，需要：

1. 复制 `config_personnel_auth.example.json` 为 `config_personnel_auth.json`
2. 填写真实的配置信息

### 📦 安装依赖

```bash
pip install -r requirements.txt
```

## 后续使用

克隆仓库后的使用步骤：

```bash
# 1. 克隆仓库
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd YOUR_REPO_NAME

# 2. 创建虚拟环境
python -m venv .venv
.venv\Scripts\Activate.ps1  # Windows
# source .venv/bin/activate  # Linux/Mac

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置
cp config_personnel_auth.example.json config_personnel_auth.json
# 然后编辑 config_personnel_auth.json 填写真实配置

# 5. 运行
python fix_personnel_auth.py --mode safe
```

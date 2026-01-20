# 人员授权凭证修复工具 / Data Fix Tool

从某个网络 HTTP API 中获取数据并更新到数据库表中

## 项目说明

本工具用于修复 PostgreSQL 数据库中人员授权凭证的脏数据问题。

### 业务背景

数据库 `public.personnel_authorization` 表中的 `authorization_credentials` 字段存在脏数据（值为"true"），需要将其更新为正确的 ID 值。

### 修复逻辑

1. **从 HTTP API 获取数据映射**

   - 调用 API 接口获取所有人员数据
   - 提取 `id` 和 `idCard` 字段
   - 构建 `idCard` → `id` 的映射关系

2. **查询需要修复的脏数据**

   - 从 `personnel_authorization` 表查询 `authorization_credentials='true'` 的记录
   - 通过 `user_id` 关联 `rbac_sys_user_test` 表
   - 获取对应的 `phone` 字段

3. **匹配并更新**
   - 使用 `phone` 匹配 API 数据中的 `idCard`
   - 获取对应的正确 `id` 值
   - 更新 `authorization_credentials` 字段

### 数据流示意图

```
API数据: {id: "140330342", idCard: "13420985974"}
                    ↓
         phone(13420985974) ←→ idCard(13420985974)
                    ↓
      找到对应的 id: "140330342"
                    ↓
UPDATE personnel_authorization
SET authorization_credentials = '140330342'
WHERE authorization_credentials = 'true'
AND user_id = (SELECT id FROM rbac_sys_user_test WHERE phone = '13420985974')
```

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/MisterPan/data-fix-tool.git
cd data-fix-tool
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置文件

复制配置文件示例并填写真实配置：

```bash
cp config_personnel_auth.example.json config_personnel_auth.json
```

然后编辑 `config_personnel_auth.json`，填写：

- API URL 和 Access-Token
- 数据库连接信息

### 4. 运行工具

#### 安全模式（推荐）

生成 SQL 文件，不直接修改数据库：

```bash
python fix_personnel_auth.py --mode safe
```

会生成类似 `fix_personnel_auth_20260120_093700.sql` 的文件。

审核 SQL 无误后，手动执行：

```bash
# 使用psql命令行工具
psql -h your-host -p 5432 -U postgres -d your-database -f fix_personnel_auth_20260120_093700.sql
```

#### 直接执行模式

直接更新数据库（谨慎使用）：

```bash
python fix_personnel_auth.py --mode direct
```

会提示确认后执行。

## 项目结构

```
data-fix-tool/
├── fix_personnel_auth.py              # 专用修复脚本
├── config_personnel_auth.json         # 专用配置文件（不提交到Git）
├── config_personnel_auth.example.json # 配置文件示例
├── 测试_人员授权凭证修复.ipynb        # Jupyter Notebook测试版本
├── requirements.txt                   # Python依赖
├── .gitignore                         # Git忽略规则
├── GIT_COMMIT_GUIDE.md                # Git操作指南
└── README.md                          # 本文档
```

## 使用 Jupyter Notebook

项目包含交互式测试版本 `测试_人员授权凭证修复.ipynb`：

```bash
jupyter notebook 测试_人员授权凭证修复.ipynb
```

Notebook 版本支持：

- 逐步执行和测试
- 可视化数据预览
- 批量更新（使用 executemany 提高性能）

## 输出示例

```
============================================================
人员授权凭证修复工具
============================================================

步骤1: 从API获取数据...
已获取第 1 页，当前总数: 300/4021
已获取第 2 页，当前总数: 600/4021
...
已获取全部 3284 条记录

步骤2: 查询数据库中的脏数据...
从数据库查询到 1913 条需要修复的记录

步骤3: 生成更新记录...
生成 1913 条更新记录，0 条未匹配

步骤4: 执行更新（模式: safe）...
SQL语句已保存到文件: fix_personnel_auth_20260120_093700.sql

安全模式完成，请检查生成的SQL文件
============================================================
```

## 生成的 SQL 示例

```sql
-- 人员授权凭证修复SQL脚本
-- 生成时间: 2026-01-20 09:37:00
-- 总计: 1913 条语句
-- 说明: 将authorization_credentials从'true'更新为正确的ID值

-- 更新记录明细:
--   1. auth_id=10279, phone=15027085396, old='true', new='140326460'
--   2. auth_id=13027, phone=19520739436, old='true', new='140327488'
--   ...

START TRANSACTION;

UPDATE public.personnel_authorization SET authorization_credentials = '140326460' WHERE id = 10279;
UPDATE public.personnel_authorization SET authorization_credentials = '140327488' WHERE id = 13027;
...

-- 审核无误后，手动执行 COMMIT;
-- COMMIT;
```

## 注意事项

### ⚠️ 重要提醒

1. **备份数据** - 执行前务必备份数据库
2. **测试环境先行** - 在测试环境充分验证
3. **审核 SQL** - 安全模式下仔细审核生成的 SQL
4. **验证结果** - 更新后验证数据正确性
5. **API 可用性** - 确保 API 服务正常运行
6. **敏感信息保护** - 不要提交包含真实密码和 Token 的配置文件

### 数据验证

更新后可以运行以下 SQL 验证：

```sql
-- 检查还有多少条'true'的记录
SELECT COUNT(*)
FROM public.personnel_authorization
WHERE authorization_credentials = 'true';

-- 查看更新后的数据样例
SELECT pa.id, pa.user_id, u.phone, pa.authorization_credentials
FROM public.personnel_authorization pa
INNER JOIN public.rbac_sys_user_test u ON pa.user_id = u.id
LIMIT 10;
```

### 故障排查

#### 问题 1: API 连接失败

- 检查网络连接
- 确认 API URL 正确
- 验证 Access-Token 是否有效
- 检查防火墙设置

#### 问题 2: 数据库连接失败

- 检查数据库地址和端口
- 验证用户名密码
- 确认数据库服务运行中
- 检查防火墙规则

#### 问题 3: 数据匹配失败

- 检查 phone 字段格式是否一致
- 确认 API 返回的 idCard 字段值正确
- 查看日志中的未匹配记录

## 性能优化

- **批量更新**: Notebook 版本使用 `executemany()` 批量执行，性能提升 10-20 倍
- **分页获取**: API 数据分页获取，支持大量数据
- **分批提交**: 数据库更新支持分批提交，避免长事务

## 许可证

MIT License

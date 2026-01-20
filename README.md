# 人员授权凭证修复工具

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

### 1. 安装依赖

```bash
cd data-fix-tool
pip install -r requirements.txt
```

### 2. 配置文件

配置文件 `config_personnel_auth.json` 已包含测试环境配置：

```json
{
  "api": {
    "url": "http://10.82.27.76:9111/api/access/user/info/list",
    ...
  },
  "database": {
    "type": "postgresql",
    "host": "10.82.27.161",
    "port": 5432,
    "user": "postgres",
    "password": "TGc*o0vNh$tV",
    "database": "smartbuilding",
    "schema": "public",
    "target_table": "personnel_authorization",
    "user_table": "rbac_sys_user_test"
  }
}
```

### 3. 运行工具

#### 安全模式（推荐）

生成 SQL 文件，不直接修改数据库：

```bash
python fix_personnel_auth.py --mode safe
```

会生成类似 `fix_personnel_auth_20260120_093700.sql` 的文件。

审核 SQL 无误后，手动执行：

```bash
# 使用psql命令行工具
psql -h 10.82.27.161 -p 5432 -U postgres -d smartbuilding -f fix_personnel_auth_20260120_093700.sql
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
├── fix_personnel_auth.py          # 专用修复脚本
├── config_personnel_auth.json     # 专用配置文件
├── data_fix_tool.py               # 通用修复工具
├── config.json                    # 通用配置模板
├── requirements.txt               # Python依赖
├── README_数据修复工具.md         # 通用工具文档
├── 数据修复工具.ipynb             # Jupyter Notebook版本
└── README.md                      # 本文档
```

## 使用步骤详解

### 步骤 1: 测试数据库连接

```python
import psycopg2

conn = psycopg2.connect(
    host="10.82.27.161",
    port=5432,
    user="postgres",
    password="TGc*o0vNh$tV",
    database="smartbuilding"
)
print("连接成功!")
conn.close()
```

### 步骤 2: 测试 API 连接

```python
import requests

response = requests.get(
    "http://10.82.27.76:9111/api/access/user/info/list",
    params={"size": 10, "current": 1}
)
print(response.json())
```

### 步骤 3: 运行修复工具

```bash
# 安全模式
python fix_personnel_auth.py --mode safe

# 查看生成的SQL
cat fix_personnel_auth_*.sql

# 确认无误后执行
psql -h 10.82.27.161 -U postgres -d smartbuilding -f fix_personnel_auth_*.sql
```

## 输出示例

```
============================================================
人员授权凭证修复工具
============================================================

步骤1: 从API获取数据...
已获取第 1 页，当前总数: 100/4021
已获取第 2 页，当前总数: 200/4021
...
已获取全部 4021 条记录

步骤2: 查询数据库中的脏数据...
从数据库查询到 156 条需要修复的记录

步骤3: 生成更新记录...
生成 150 条更新记录，6 条未匹配

步骤4: 执行更新（模式: safe）...
SQL语句已保存到文件: fix_personnel_auth_20260120_093700.sql

安全模式完成，请检查生成的SQL文件: fix_personnel_auth_20260120_093700.sql

============================================================
处理完成
============================================================
```

## 生成的 SQL 示例

```sql
-- 人员授权凭证修复SQL脚本
-- 生成时间: 2026-01-20 09:37:00
-- 总计: 150 条语句
-- 说明: 将authorization_credentials从'true'更新为正确的ID值

-- 更新记录明细:
--   1. auth_id=1001, phone=13420985974, old='true', new='140330342'
--   2. auth_id=1002, phone=15800043627, old='true', new='140330339'
--   ...

START TRANSACTION;

UPDATE public.personnel_authorization SET authorization_credentials = '140330342' WHERE id = 1001;
UPDATE public.personnel_authorization SET authorization_credentials = '140330339' WHERE id = 1002;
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
- 验证防火墙设置

#### 问题 2: 数据库连接失败

- 检查数据库地址和端口
- 验证用户名密码
- 确认数据库服务运行中
- 检查防火墙规则

#### 问题 3: 数据匹配失败

- 检查 phone 字段格式是否一致
- 确认 API 返回的 idCard 字段值正确
- 查看日志中的未匹配记录

## 其他工具

本文件夹还包含通用版数据修复工具：

- **`data_fix_tool.py`** - 通用命令行工具
- **`数据修复工具.ipynb`** - Jupyter Notebook 交互式版本
- **`README_数据修复工具.md`** - 通用工具详细文档

这些工具可以根据不同的业务场景灵活定制。

## 技术支持

如遇问题，请检查：

1. 日志输出中的错误信息
2. 生成的 SQL 文件内容
3. 数据库表结构和权限

## 许可

MIT License

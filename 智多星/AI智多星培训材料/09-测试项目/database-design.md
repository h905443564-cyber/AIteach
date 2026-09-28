# 交易综合分析系统数据库设计

## 1. 数据库选择

考虑到项目需求（不超过10万条交易记录），推荐使用 **SQLite** 作为数据库解决方案，原因如下：

- **轻量级**：SQLite是文件型数据库，无需单独的数据库服务器
- **易于部署**：只需一个文件，适合嵌入式应用
- **性能足够**：对于10万条记录的规模，SQLite的性能完全满足需求
- **易于维护**：无需复杂的数据库管理和配置
- **跨平台**：支持所有主流操作系统

## 2. 数据库表结构设计

### 2.1 交易记录表（transactions）

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 交易记录ID |
| `merchant_id` | `VARCHAR(50)` | `NOT NULL` | 商户号 |
| `transaction_type` | `VARCHAR(20)` | `NOT NULL` | 交易类型（支付、转账、退款等） |
| `business_type` | `VARCHAR(50)` | | 业务类型 |
| `bank_code` | `VARCHAR(20)` | | 银行代码 |
| `card_type` | `VARCHAR(20)` | | 卡类型（借记卡、信用卡等） |
| `account_type` | `VARCHAR(20)` | | 账户属性（对公、对私等） |
| `card_number` | `VARCHAR(30)` | `NOT NULL` | 卡号 |
| `account_name` | `VARCHAR(100)` | `NOT NULL` | 户名 |
| `amount` | `DECIMAL(12,2)` | `NOT NULL` | 交易金额（元） |
| `transaction_time` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | 交易时间 |
| `status` | `VARCHAR(20)` | | 交易状态 |
| `channel` | `VARCHAR(50)` | | 交易渠道 |
| `file_id` | `VARCHAR(50)` | | 文件序号（用于指定交易分析） |
| `record_id` | `VARCHAR(50)` | | 记录序号（用于指定交易分析） |

### 2.2 商户表（merchants）

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 商户ID |
| `merchant_id` | `VARCHAR(50)` | `UNIQUE NOT NULL` | 商户号 |
| `merchant_name` | `VARCHAR(100)` | `NOT NULL` | 商户名称 |
| `status` | `VARCHAR(20)` | `NOT NULL` | 商户状态（正常、已冻结、已关闭等） |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | 更新时间 |

### 2.3 银行表（banks）

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 银行ID |
| `bank_code` | `VARCHAR(20)` | `UNIQUE NOT NULL` | 银行代码 |
| `bank_name` | `VARCHAR(100)` | `NOT NULL` | 银行名称 |

### 2.4 协议表（protocols）

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 协议ID |
| `protocol_type` | `VARCHAR(50)` | `NOT NULL` | 协议类型（快捷协议等） |
| `card_number` | `VARCHAR(30)` | `NOT NULL` | 卡号 |
| `account_name` | `VARCHAR(100)` | `NOT NULL` | 户名 |
| `status` | `VARCHAR(20)` | `NOT NULL` | 协议状态（正常、过期等） |
| `signed_at` | `TIMESTAMP` | `NOT NULL` | 签约时间 |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | 更新时间 |
| `adapt_channel` | `VARCHAR(50)` | | 适应渠道 |

### 2.5 风控规则表（risk_rules）

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 规则ID |
| `rule_name` | `VARCHAR(100)` | `NOT NULL` | 规则名称 |
| `rule_type` | `VARCHAR(50)` | `NOT NULL` | 规则类型（业务风控、黑名单等） |
| `description` | `TEXT` | | 规则描述 |
| `is_active` | `BOOLEAN` | `DEFAULT 1` | 是否启用 |

### 2.6 错误码表（error_codes）

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 错误码ID |
| `error_code` | `VARCHAR(20)` | `UNIQUE NOT NULL` | 错误码 |
| `error_message` | `VARCHAR(255)` | `NOT NULL` | 错误信息 |
| `keyword` | `VARCHAR(100)` | | 关键词 |
| `solution` | `TEXT` | | 处理办法 |
| `help_link` | `VARCHAR(255)` | | 帮助手册链接 |

## 3. 索引设计

为了提高查询性能，建议在以下字段上创建索引：

### 3.1 交易记录表索引

- `merchant_id`：加速按商户号查询
- `transaction_type`：加速按交易类型查询
- `transaction_time`：加速按时间范围查询
- `card_number`：加速按卡号查询
- `file_id, record_id`：加速指定交易分析查询

### 3.2 商户表索引

- `merchant_id`：唯一索引，加速商户号查询

### 3.3 银行表索引

- `bank_code`：唯一索引，加速银行代码查询

### 3.4 协议表索引

- `card_number`：加速按卡号查询协议
- `protocol_type`：加速按协议类型查询

## 4. 数据库初始化和迁移

### 4.1 初始化脚本

创建一个 `init.sql` 文件，包含所有表的创建语句：

```sql
-- 创建商户表
CREATE TABLE IF NOT EXISTS merchants (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  merchant_id VARCHAR(50) UNIQUE NOT NULL,
  merchant_name VARCHAR(100) NOT NULL,
  status VARCHAR(20) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建银行表
CREATE TABLE IF NOT EXISTS banks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  bank_code VARCHAR(20) UNIQUE NOT NULL,
  bank_name VARCHAR(100) NOT NULL
);

-- 创建交易记录表
CREATE TABLE IF NOT EXISTS transactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  merchant_id VARCHAR(50) NOT NULL,
  transaction_type VARCHAR(20) NOT NULL,
  business_type VARCHAR(50),
  bank_code VARCHAR(20),
  card_type VARCHAR(20),
  account_type VARCHAR(20),
  card_number VARCHAR(30) NOT NULL,
  account_name VARCHAR(100) NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  transaction_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  status VARCHAR(20),
  channel VARCHAR(50),
  file_id VARCHAR(50),
  record_id VARCHAR(50)
);

-- 创建协议表
CREATE TABLE IF NOT EXISTS protocols (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  protocol_type VARCHAR(50) NOT NULL,
  card_number VARCHAR(30) NOT NULL,
  account_name VARCHAR(100) NOT NULL,
  status VARCHAR(20) NOT NULL,
  signed_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  adapt_channel VARCHAR(50)
);

-- 创建风控规则表
CREATE TABLE IF NOT EXISTS risk_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  rule_name VARCHAR(100) NOT NULL,
  rule_type VARCHAR(50) NOT NULL,
  description TEXT,
  is_active BOOLEAN DEFAULT 1
);

-- 创建错误码表
CREATE TABLE IF NOT EXISTS error_codes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  error_code VARCHAR(20) UNIQUE NOT NULL,
  error_message VARCHAR(255) NOT NULL,
  keyword VARCHAR(100),
  solution TEXT,
  help_link VARCHAR(255)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_transactions_merchant_id ON transactions(merchant_id);
CREATE INDEX IF NOT EXISTS idx_transactions_transaction_type ON transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_transactions_transaction_time ON transactions(transaction_time);
CREATE INDEX IF NOT EXISTS idx_transactions_card_number ON transactions(card_number);
CREATE INDEX IF NOT EXISTS idx_transactions_file_record ON transactions(file_id, record_id);
CREATE INDEX IF NOT EXISTS idx_protocols_card_number ON protocols(card_number);
CREATE INDEX IF NOT EXISTS idx_protocols_protocol_type ON protocols(protocol_type);
```

### 4.2 示例数据

创建一个 `seed.sql` 文件，包含一些示例数据：

```sql
-- 插入示例银行数据
INSERT INTO banks (bank_code, bank_name) VALUES
('ICBC', '中国工商银行'),
('CCB', '中国建设银行'),
('ABC', '中国农业银行'),
('BOC', '中国银行'),
('PSBC', '中国邮政储蓄银行');

-- 插入示例商户数据
INSERT INTO merchants (merchant_id, merchant_name, status) VALUES
('MER001', '测试商户1', '正常'),
('MER002', '测试商户2', '正常'),
('MER003', '测试商户3', '已冻结');

-- 插入示例错误码数据
INSERT INTO error_codes (error_code, error_message, keyword, solution, help_link) VALUES
('3999', '开发过高拒绝交易，请销后再试', '并发超限拦截', '系统默认TPS 20,可根据商户交易特征，向数据中心申请调高TPS配置', 'https://isv-test.allinpay.com/doc/163/#mcetoc_1i0nq3ap241'),
('1000', '系统整代，请销后再试/系统整忙，请稍后再试', '报文字段错误拦截', '引导商户对比接口报文规范，检查报文字段', 'https://isv-test.allinpay.com/doc/163/#mcetoc_1i0nmq0i3pp'),
('1000', '签名不符', '验签错误拦截', '排查商户生成的私钥和在通联系统上传的公钥是否是一对，如不是可在对应角色更新公钥', 'https://isv-test.allinpay.com/doc/163/#mcetoc_1i1f01bv24li');

-- 插入示例交易数据
INSERT INTO transactions (merchant_id, transaction_type, business_type, bank_code, card_type, account_type, card_number, account_name, amount, status, channel, file_id, record_id) VALUES
('MER001', '支付', '线上支付', 'ICBC', '借记卡', '对私', '6222021234567890123', '张三', 100.00, '成功', 'UCP-PAY-NUCC', 'FILE001', 'REC001'),
('MER001', '转账', '商户转账', 'CCB', '借记卡', '对公', '6227001234567890456', '李四', 500.00, '成功', 'UCP-TRANS-NUCC', 'FILE001', 'REC002'),
('MER002', '退款', '线上退款', 'ABC', '信用卡', '对私', '4367421234567890789', '王五', 200.00, '失败', 'UCP-REFUND-NUCC', 'FILE002', 'REC001');

-- 插入示例协议数据
INSERT INTO protocols (protocol_type, card_number, account_name, status, signed_at, adapt_channel) VALUES
('快捷协议', '6222021234567890123', '张三', '正常', '2024-03-25 11:39:30', '网联快捷'),
('商委协议', '6227001234567890456', '李四', '正常', '2024-03-20 10:15:00', '银联商委');

-- 插入示例风控规则数据
INSERT INTO risk_rules (rule_name, rule_type, description, is_active) VALUES
('并发限制', '业务风控', '限制商户并发交易数量', 1),
('黑名单检测', '黑名单', '检测交易是否涉及黑名单', 1),
('渠道限额', '业务风控', '检测交易是否超出渠道限额', 1);
```

## 5. 与前端应用集成

### 5.1 数据库连接

使用 Node.js 作为后端，通过 `sqlite3` 模块连接数据库：

```javascript
const sqlite3 = require('sqlite3').verbose();
const db = new sqlite3.Database('./transaction_analysis.db');

// 执行SQL查询
db.all('SELECT * FROM transactions WHERE merchant_id = ?', ['MER001'], (err, rows) => {
  if (err) {
    console.error(err.message);
  }
  console.log(rows);
});

// 关闭数据库连接
db.close();
```

### 5.2 API 设计

设计以下 API 接口来支持前端功能：

1. **获取交易列表**：`GET /api/transactions`
2. **获取交易详情**：`GET /api/transactions/:id`
3. **创建交易**：`POST /api/transactions`
4. **获取商户信息**：`GET /api/merchants/:merchantId`
5. **获取银行信息**：`GET /api/banks`
6. **获取协议信息**：`GET /api/protocols?cardNumber=xxx`
7. **获取风控规则**：`GET /api/risk-rules`
8. **获取错误码信息**：`GET /api/error-codes/:code`
9. **提交问题反馈**：`POST /api/feedback`

### 5.3 性能优化

1. **分页查询**：对于交易列表，使用分页查询减少单次查询的数据量
2. **索引优化**：确保在常用查询字段上创建索引
3. **缓存策略**：对于频繁访问的数据（如银行信息、错误码等），使用内存缓存
4. **批量操作**：对于批量插入或更新操作，使用事务提高性能

## 6. 数据安全

1. **参数验证**：对所有输入参数进行严格验证，防止 SQL 注入
2. **数据加密**：对敏感数据（如卡号）进行加密存储
3. **访问控制**：实现基于角色的访问控制，限制数据访问权限
4. **日志记录**：记录所有数据库操作日志，便于审计和故障排查

## 7. 扩展考虑

如果未来数据量增长超过10万条，可以考虑以下扩展方案：

1. **迁移到 PostgreSQL**：PostgreSQL 对大数据量的支持更好
2. **分表策略**：按时间或商户号对交易表进行分表
3. **读写分离**：实现主从复制，将读操作分发到从库
4. **缓存层**：引入 Redis 等缓存系统，减少数据库压力

## 8. 总结

本数据库设计方案针对交易综合分析系统的需求，选择了轻量级的 SQLite 数据库，并设计了合理的表结构和索引。该方案能够满足不超过10万条交易记录的存储和查询需求，同时为未来的扩展预留了空间。
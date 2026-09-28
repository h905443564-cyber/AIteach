<template>
  <div class="app">
    <!-- 顶部导航栏 -->
    <header class="header">
      <div class="header-content">
        <h1>交易综合分析系统</h1>
        <div class="header-info">
          <span class="user-info">欢迎，运营人员</span>
          <span class="system-time">{{ currentTime }}</span>
        </div>
      </div>
    </header>
    
    <!-- 主要内容区域 -->
    <main class="main-content">
      <!-- 交易匹配模式选择 -->
      <section class="mode-selector">
        <div class="mode-tabs">
          <button 
            class="mode-tab" 
            :class="{ active: mode === 'specified' }"
            @click="mode = 'specified'"
          >
            指定交易分析
          </button>
          <span class="tab-separator">→</span>
          <button 
            class="mode-tab" 
            :class="{ active: mode === 'custom' }"
            @click="mode = 'custom'"
          >
            自定义交易匹配
          </button>
        </div>
        
        <!-- 交易匹配条件录入 -->
        <div class="input-section">
          <!-- 指定系统交易匹配 -->
          <div v-if="mode === 'specified'" class="input-row">
            <div class="input-group">
              <label>文件序号</label>
              <input type="text" v-model="specifiedForm.fileId" placeholder="请输入文件序号" />
            </div>
            <div class="input-group">
              <label>记录序号</label>
              <input type="text" v-model="specifiedForm.recordId" placeholder="请输入记录序号" />
            </div>
            <div class="input-group">
              <label>记录序号</label>
              <input type="text" placeholder="请输入记录序号" />
            </div>
            <div class="input-group button-group">
              <button @click="match" class="match-button">匹配</button>
            </div>
          </div>
          
          <!-- 模拟交易匹配 -->
          <div v-if="mode === 'custom'" class="input-row">
            <div class="input-group">
              <label>商户号 *</label>
              <input type="text" v-model="customForm.merchantId" placeholder="请输入商户号" />
            </div>
            <div class="input-group">
              <label>交易类型 *</label>
              <select v-model="customForm.transactionType">
                <option value="">请选择交易类型</option>
                <option value="支付">支付</option>
                <option value="转账">转账</option>
                <option value="退款">退款</option>
              </select>
            </div>
            <div class="input-group">
              <label>业务类型</label>
              <input type="text" v-model="customForm.businessType" placeholder="请输入业务类型" />
            </div>
            <div class="input-group">
              <label>银行代码</label>
              <input type="text" v-model="customForm.bankCode" placeholder="请输入银行代码" />
            </div>
            <div class="input-group">
              <label>卡类型</label>
              <select v-model="customForm.cardType">
                <option value="">请选择卡类型</option>
                <option value="借记卡">借记卡</option>
                <option value="信用卡">信用卡</option>
              </select>
            </div>
            <div class="input-group">
              <label>账户属性</label>
              <select v-model="customForm.accountType">
                <option value="">请选择账户属性</option>
                <option value="对公">对公</option>
                <option value="对私">对私</option>
              </select>
            </div>
            <div class="input-group">
              <label>卡号 *</label>
              <input type="text" v-model="customForm.cardNumber" placeholder="请输入卡号" />
            </div>
            <div class="input-group">
              <label>户名 *</label>
              <input type="text" v-model="customForm.accountName" placeholder="请输入户名" />
            </div>
            <div class="input-group">
              <label>金额（元） *</label>
              <input type="number" v-model="customForm.amount" placeholder="请输入金额" step="0.01" />
            </div>
            <div class="input-group button-group">
              <button @click="match" class="match-button">匹配</button>
              <button @click="viewMatchProcess" class="secondary-button">查看匹配过程</button>
              <button @click="viewHelp" class="secondary-button">查看帮助手册</button>
            </div>
          </div>
        </div>
      </section>
      
      <!-- 分析结果区域 -->
      <section v-if="analysisResult" class="result-section">
        <h2 class="result-title">交易综合分析结果</h2>
        
        <div class="transaction-type">快捷协议支付</div>
        
        <!-- 产品配置 -->
        <div class="result-group">
          <h3 class="group-title">
            <span class="group-icon">|</span>
            产品配置
          </h3>
          <div class="result-grid">
            <div class="result-item">
              <span class="item-label">商户状态</span>
              <span class="item-value">正常</span>
            </div>
            <div class="result-item">
              <span class="item-label">交易接口权限</span>
              <span class="item-value error">未开通 (xx接口未开通)</span>
            </div>
            <div class="result-item">
              <span class="item-label">受理渠道</span>
              <span class="item-value">XML/HTML/未开通</span>
              <a href="#" class="help-link">帮助手册</a>
            </div>
            <div class="result-item">
              <span class="item-label">可用业务类型</span>
              <span class="item-value error">否 (当前未配置xx业务代码)</span>
              <a href="#" class="help-link">帮助手册</a>
            </div>
          </div>
        </div>
        
        <!-- 协议状态 -->
        <div class="result-group">
          <h3 class="group-title">
            <span class="group-icon">|</span>
            协议状态
          </h3>
          <div class="result-grid">
            <div class="result-item">
              <span class="item-label">是否校验协议</span>
              <span class="item-value">是</span>
            </div>
            <div class="result-item">
              <span class="item-label">预测签约协议类型</span>
              <span class="item-value">快捷协议</span>
            </div>
          </div>
          
          <!-- 协议状态表格 -->
          <div class="protocol-table">
            <table>
              <thead>
                <tr>
                  <th>协议类型</th>
                  <th>签约时间</th>
                  <th>更新时间</th>
                  <th>状态</th>
                  <th>户名是否一致</th>
                  <th>证件是否一致</th>
                  <th>手机是否一致</th>
                  <th>适应渠道</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>快捷协议</td>
                  <td>2024-03-25 11:39:30</td>
                  <td>2024-03-25 11:39:30</td>
                  <td class="status-normal">正常</td>
                  <td>是</td>
                  <td>无</td>
                  <td>无</td>
                  <td>网联快捷</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        
        <!-- 风控检测 -->
        <div class="result-group">
          <h3 class="group-title">
            <span class="group-icon">|</span>
            风控检测
          </h3>
          <div class="result-grid">
            <div class="result-item">
              <span class="item-label">是否触发系统风控</span>
              <span class="item-value error">是 (当前未配置xx业务代码)</span>
              <a href="#" class="help-link">帮助手册</a>
            </div>
          </div>
        </div>
        
        <!-- 路由匹配 -->
        <div class="result-group">
          <h3 class="group-title">
            <span class="group-icon">|</span>
            路由匹配
            <a href="#" class="process-link">查看匹配过程</a>
          </h3>
          <div class="result-grid">
            <div class="result-item">
              <span class="item-label">匹配结果</span>
              <span class="item-value">成功匹配渠道数：1</span>
            </div>
            <div class="result-item">
              <span class="item-label">预匹配的渠道</span>
              <span class="item-value">银联A01</span>
            </div>
          </div>
        </div>
        
        <!-- 渠道返回结果 -->
        <div class="result-group">
          <h3 class="group-title">
            <span class="group-icon">|</span>
            渠道返回结果
          </h3>
          <div class="result-grid">
            <div class="result-item">
              <span class="item-label">是否通过</span>
              <span class="item-value">通过</span>
              <a href="#" class="help-link">帮助手册</a>
            </div>
          </div>
        </div>
        
        <!-- 问题反馈 -->
        <div v-if="mode === 'specified'" class="feedback-section">
          <h3 class="group-title">
            <span class="group-icon">|</span>
            问题反馈
          </h3>
          <textarea v-model="feedback" placeholder="请输入您的问题或建议" rows="3" class="feedback-textarea"></textarea>
          <div class="feedback-buttons">
            <button class="unresolved-button">未解决</button>
            <button class="resolved-button">已解决</button>
          </div>
        </div>
        
        <!-- AI分析按钮 -->
        <div class="ai-analysis">
          <button class="ai-button">
            <i class="icon ai-icon"></i>
            AI 分析
          </button>
        </div>
      </section>
    </main>
    
    <!-- 底部信息 -->
    <footer class="footer">
      <div class="footer-content">
        <p>© 2026 交易综合分析系统 | 版本 1.0.0</p>
      </div>
    </footer>
  </div>
</template>

<script>
export default {
  name: 'App',
  data() {
    return {
      mode: 'custom', // 默认使用模拟交易匹配模式
      specifiedForm: {
        fileId: '',
        recordId: ''
      },
      customForm: {
        merchantId: '',
        transactionType: '',
        businessType: '',
        bankCode: '',
        cardType: '',
        accountType: '',
        cardNumber: '',
        accountName: '',
        amount: ''
      },
      analysisResult: null,
      feedback: '',
      currentTime: ''
    }
  },
  mounted() {
    this.updateCurrentTime();
    setInterval(this.updateCurrentTime, 1000);
  },
  methods: {
    updateCurrentTime() {
      const now = new Date();
      this.currentTime = now.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
      });
    },
    match() {
      // 模拟匹配过程，实际项目中应调用后端API
      this.analysisResult = {
        transactionType: '实时付款',
        status: '成功',
        productConfig: {
          merchantStatus: '正常',
          apiPermission: '已开通',
          acceptChannel: 'XML系统对接',
          businessType: '已配置',
          validationResult: '通过'
        },
        riskControl: {
          isTriggered: false,
          reason: ''
        },
        routeMatch: {
          result: '0000 渠道匹配成功',
          channel: 'UCP-PAY-NUCC'
        },
        channelResult: '3999 YBLA01816078@@客户账号@@@22001370100055014520 @@支付控制状态不允'
      }
    },
    viewMatchProcess() {
      // 查看匹配过程，实际项目中应跳转到详细页面或弹出模态框
      alert('查看匹配过程功能待实现')
    },
    viewHelp() {
      // 查看帮助手册，实际项目中应跳转到帮助页面
      alert('查看帮助手册功能待实现')
    },
    submitFeedback() {
      // 提交反馈，实际项目中应调用后端API
      if (this.feedback) {
        alert('反馈提交成功！')
        this.feedback = ''
      } else {
        alert('请输入反馈内容')
      }
    }
  }
}
</script>

<style>
* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

:root {
  --primary-color: #1890ff;
  --primary-hover: #40a9ff;
  --secondary-color: #f0f0f0;
  --secondary-hover: #e0e0e0;
  --success-color: #52c41a;
  --success-bg: #f6ffed;
  --success-border: #b7eb8f;
  --error-color: #ff4d4f;
  --error-bg: #fff2f0;
  --error-border: #ffccc7;
  --ai-color: #722ed1;
  --ai-hover: #9254de;
  --text-primary: #333;
  --text-secondary: #666;
  --text-light: #999;
  --border-color: #e8e8e8;
  --bg-light: #f5f5f5;
  --bg-white: #ffffff;
  --shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  --radius: 4px;
  --transition: all 0.3s ease;
}

body {
  font-family: 'PingFang SC', 'Helvetica Neue', Arial, sans-serif;
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-primary);
  background-color: #f0f2f5;
}

.app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* 顶部导航栏 */
.header {
  background-color: var(--primary-color);
  color: white;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  position: sticky;
  top: 0;
  z-index: 100;
}

.header-content {
  max-width: 1600px;
  margin: 0 auto;
  padding: 0 32px;
  height: 64px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header h1 {
  font-size: 18px;
  font-weight: 600;
  margin: 0;
}

.header-info {
  display: flex;
  align-items: center;
  gap: 20px;
}

.user-info {
  font-size: 14px;
}

.system-time {
  font-size: 14px;
  opacity: 0.9;
}

/* 主要内容区域 */
.main-content {
  flex: 1;
  max-width: 1600px;
  margin: 0 auto;
  padding: 32px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

/* 模式选择器 */
.mode-selector {
  background-color: var(--bg-white);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 24px;
}

/* 模式选项卡 */
.mode-tabs {
  display: flex;
  align-items: center;
  margin-bottom: 24px;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 16px;
}

.mode-tab {
  background: none;
  border: none;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
  padding: 8px 16px;
  cursor: pointer;
  transition: var(--transition);
  border-bottom: 2px solid transparent;
}

.mode-tab:hover {
  color: var(--primary-color);
}

.mode-tab.active {
  color: var(--primary-color);
  border-bottom-color: var(--primary-color);
}

.tab-separator {
  margin: 0 12px;
  color: var(--text-light);
}

/* 输入区域 */
.input-section {
  margin-top: 16px;
}

/* 行内输入 */
.input-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
}

.input-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1 1 calc(25% - 16px);
  min-width: 280px;
}

.input-group label {
  font-size: 14px;
  color: var(--text-secondary);
  white-space: nowrap;
  min-width: 80px;
}

.input-group input,
.input-group select {
  flex: 1;
  padding: 6px 12px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius);
  font-size: 14px;
  transition: var(--transition);
  min-width: 150px;
}

.input-group input:focus,
.input-group select:focus {
  outline: none;
  border-color: var(--primary-color);
  box-shadow: 0 0 0 2px rgba(24, 144, 255, 0.2);
}

.input-group.button-group {
  flex: 1 1 100%;
  justify-content: flex-start;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border-color);
}

/* 表单网格 */
.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 24px;
  margin-bottom: 24px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-item label {
  font-size: 14px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 4px;
}

.form-item input,
.form-item select {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius);
  font-size: 14px;
  transition: var(--transition);
  background-color: var(--bg-white);
}

.form-item input:focus,
.form-item select:focus {
  outline: none;
  border-color: var(--primary-color);
  box-shadow: 0 0 0 2px rgba(24, 144, 255, 0.2);
}

.form-item.button-item {
  flex-direction: row;
  align-items: flex-end;
  gap: 12px;
}

/* 按钮样式 */
.match-button {
  background-color: var(--primary-color);
  color: white;
  border: none;
  padding: 8px 24px;
  border-radius: var(--radius);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: var(--transition);
}

.match-button:hover {
  background-color: var(--primary-hover);
  box-shadow: 0 2px 8px rgba(24, 144, 255, 0.3);
}

.secondary-button {
  background-color: var(--bg-white);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  padding: 8px 16px;
  border-radius: var(--radius);
  font-size: 14px;
  cursor: pointer;
  transition: var(--transition);
}

.secondary-button:hover {
  background-color: var(--secondary-hover);
  border-color: var(--primary-color);
}

/* 结果区域 */
.result-section {
  background-color: var(--bg-white);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 32px;
}

.result-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.transaction-type {
  font-size: 16px;
  font-weight: 500;
  color: var(--text-primary);
  margin-bottom: 24px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border-color);
}

/* 结果组 */
.result-group {
  margin-bottom: 32px;
}

.group-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.group-icon {
  color: var(--primary-color);
  font-weight: bold;
}

/* 结果网格 */
.result-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.result-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background-color: var(--bg-light);
  border-radius: var(--radius);
  border: 1px solid var(--border-color);
}

.item-label {
  font-size: 14px;
  color: var(--text-secondary);
  white-space: nowrap;
  min-width: 120px;
}

.item-value {
  font-size: 14px;
  color: var(--text-primary);
  font-weight: 500;
  flex: 1;
}

.item-value.error {
  color: var(--error-color);
}

.help-link {
  font-size: 12px;
  color: var(--primary-color);
  text-decoration: none;
  margin-left: 8px;
}

.help-link:hover {
  text-decoration: underline;
}

.process-link {
  font-size: 12px;
  color: var(--primary-color);
  text-decoration: none;
  margin-left: 12px;
  font-weight: normal;
}

.process-link:hover {
  text-decoration: underline;
}

/* 协议表格 */
.protocol-table {
  margin-top: 16px;
  overflow-x: auto;
}

.protocol-table table {
  width: 100%;
  border-collapse: collapse;
  border: 1px solid var(--border-color);
  border-radius: var(--radius);
  overflow: hidden;
}

.protocol-table th,
.protocol-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid var(--border-color);
  border-right: 1px solid var(--border-color);
}

.protocol-table th {
  background-color: var(--bg-light);
  font-weight: 600;
  font-size: 13px;
  color: var(--text-secondary);
}

.protocol-table tr:last-child td {
  border-bottom: none;
}

.protocol-table td:last-child {
  border-right: none;
}

.status-normal {
  color: var(--success-color);
  font-weight: 500;
}

/* 反馈区域 */
.feedback-section {
  margin-top: 32px;
  padding: 24px;
  background-color: var(--bg-light);
  border-radius: var(--radius);
  border: 1px solid var(--border-color);
}

.feedback-textarea {
  width: 100%;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius);
  font-size: 14px;
  resize: vertical;
  margin: 16px 0;
  background-color: var(--bg-white);
  transition: var(--transition);
}

.feedback-textarea:focus {
  outline: none;
  border-color: var(--primary-color);
  box-shadow: 0 0 0 2px rgba(24, 144, 255, 0.2);
}

.feedback-buttons {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
}

.unresolved-button {
  background-color: var(--bg-white);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  padding: 8px 24px;
  border-radius: var(--radius);
  font-size: 14px;
  cursor: pointer;
  transition: var(--transition);
}

.unresolved-button:hover {
  background-color: var(--secondary-hover);
  border-color: var(--primary-color);
}

.resolved-button {
  background-color: var(--primary-color);
  color: white;
  border: none;
  padding: 8px 24px;
  border-radius: var(--radius);
  font-size: 14px;
  cursor: pointer;
  transition: var(--transition);
}

.resolved-button:hover {
  background-color: var(--primary-hover);
  box-shadow: 0 2px 8px rgba(24, 144, 255, 0.3);
}

/* AI分析按钮 */
.ai-analysis {
  margin-top: 32px;
  text-align: right;
}

.ai-button {
  background-color: var(--ai-color);
  color: white;
  border: none;
  padding: 10px 24px;
  border-radius: var(--radius);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: var(--transition);
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.ai-button:hover {
  background-color: var(--ai-hover);
  box-shadow: 0 2px 8px rgba(114, 46, 209, 0.3);
}

/* 图标样式 */
.icon {
  width: 20px;
  height: 20px;
  display: inline-block;
  background-color: var(--ai-color);
  border-radius: 4px;
  position: relative;
}

.ai-icon::after {
  content: '🤖';
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  font-size: 12px;
}

/* 底部信息 */
.footer {
  background-color: var(--bg-white);
  border-top: 1px solid var(--border-color);
  padding: 20px 0;
  margin-top: 40px;
}

.footer-content {
  max-width: 1600px;
  margin: 0 auto;
  padding: 0 32px;
  text-align: center;
  color: var(--text-light);
  font-size: 13px;
}

/* 响应式设计 */
@media (max-width: 1200px) {
  .input-row {
    flex-wrap: wrap;
    gap: 16px;
  }
  
  .input-group {
    flex: 1 1 calc(33.333% - 16px);
    min-width: 250px;
  }
  
  .input-group.button-group {
    margin-left: 0;
    width: 100%;
    justify-content: flex-start;
  }
  
  .result-grid {
    grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  }
}

@media (max-width: 768px) {
  .header-content {
    padding: 0 16px;
  }
  
  .header h1 {
    font-size: 16px;
  }
  
  .main-content {
    padding: 16px;
    gap: 16px;
  }
  
  .mode-selector {
    padding: 16px;
  }
  
  .mode-tabs {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  
  .tab-separator {
    display: none;
  }
  
  .input-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }
  
  .input-group {
    width: 100%;
  }
  
  .input-group input {
    flex: 1;
    width: auto;
  }
  
  .form-grid {
    grid-template-columns: 1fr;
    gap: 16px;
  }
  
  .form-item.button-item {
    flex-direction: column;
    align-items: stretch;
  }
  
  .result-section {
    padding: 16px;
  }
  
  .result-grid {
    grid-template-columns: 1fr;
  }
  
  .result-item {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  
  .item-label {
    min-width: auto;
  }
  
  .protocol-table {
    font-size: 12px;
  }
  
  .protocol-table th,
  .protocol-table td {
    padding: 8px;
  }
  
  .feedback-buttons {
    flex-direction: column;
  }
  
  .feedback-buttons button {
    width: 100%;
  }
}
</style>
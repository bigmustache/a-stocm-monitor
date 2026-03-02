# 📈 A 股盯盘程序

实时监控股票行情，QQ 机器人推送预警信息。

## ✨ 功能特点

- 🔄 **高频监控**：每 30 秒自动检查一次行情
- 📱 **QQ 推送**：触发预警时自动发送 QQ 消息
- ⏰ **智能运行**：仅在 A 股交易时间执行（9:30-11:30, 13:00-15:00）
- 🚨 **智能去重**：避免重复推送，涨跌幅变化≥1% 才再次提醒
- 📊 **灵活配置**：自定义股票池和预警阈值

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install akshare pandas pytz
```

### 2. 运行程序

**单次检查**：
```bash
python3 stock_monitor.py
```

**持续监控**（每 30 秒检查一次）：
```bash
python3 stock_monitor.py --loop
```

### 3. 配置说明

首次运行会自动生成 `stock_config.json`：

```json
{
  "stocks": ["000001", "000002", "600036", "601318"],
  "qqbot_openid": "你的 QQ openid",
  "price_change_threshold": 3.0,
  "volume_ratio_threshold": 2.0
}
```

## 📁 文件说明

| 文件 | 说明 |
|------|------|
| `stock_monitor.py` | 主程序 |
| `stock_config.json` | 配置文件（需自行填写 openid） |
| `stock_state.json` | 状态文件（自动创建） |
| `stock_monitor.log` | 运行日志 |

## ⏰ 交易时间

程序自动判断 A 股交易时间：
- 周一至周五
- 上午：9:30 - 11:30
- 下午：13:00 - 15:00
- 节假日需手动控制

## 📊 预警条件

- **涨跌幅预警**：默认超过 ±3% 推送
- **智能去重**：同一股票涨跌幅变化≥1% 才再次推送

## 🔧 自定义

### 修改股票池

编辑 `stock_config.json`：

```json
{
  "stocks": [
    "000001",  // 平安银行
    "600519",  // 贵州茅台
    "300750"   // 宁德时代
  ]
}
```

### 调整预警阈值

```json
{
  "price_change_threshold": 5.0  // 涨跌幅超过 5% 才推送
}
```

## 📝 日志查看

```bash
# 实时查看日志
tail -f stock_monitor.log

# 查看最近 20 条
tail -20 stock_monitor.log
```

## 🛠️ 扩展开发

可以添加更多功能：
- [ ] 量比预警
- [ ] 突破关键价位预警
- [ ] 板块联动监控
- [ ] 龙虎榜数据
- [ ] 财报公告提醒

## 📄 License

MIT

---

**祝投资顺利！📈💰**

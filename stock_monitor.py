#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A 股盯盘程序 - 高频监控版
- 每 30 秒检查一次行情
- 仅在交易日开市时间运行
- 通过 QQ 机器人推送重要信息
"""

import akshare as ak
import pandas as pd
from datetime import datetime, time, timedelta
import pytz
import json
import os
import time as time_module
from pathlib import Path

# 配置
CONFIG_FILE = Path(__file__).parent / "stock_config.json"
LOG_FILE = Path(__file__).parent / "stock_monitor.log"
STATE_FILE = Path(__file__).parent / "stock_state.json"

# 监控间隔（秒）
CHECK_INTERVAL = 30

# A 股交易时间（北京时间）
MARKET_OPEN = time(9, 30)
MARKET_CLOSE = time(15, 0)
MORNING_CLOSE = time(11, 30)
AFTERNOON_OPEN = time(13, 0)


def load_config():
    """加载配置文件"""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    else:
        config = {
            "stocks": ["000001", "000002", "600000", "600036", "601318"],
            "qqbot_openid": "46B87E05243C6C7D528D90E1795E7624",
            "price_change_threshold": 3.0,
            "volume_ratio_threshold": 2.0,
        }
        save_config(config)
        return config


def save_config(config):
    """保存配置文件"""
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def load_state():
    """加载状态（避免重复推送）"""
    if STATE_FILE.exists():
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"last_alert": {}}


def save_state(state):
    """保存状态"""
    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def is_trading_time():
    """判断当前是否在交易时间内"""
    tz = pytz.timezone('Asia/Shanghai')
    now = datetime.now(tz)
    current_time = now.time()
    
    if now.weekday() >= 5:
        return False
    
    if MORNING_CLOSE <= current_time < AFTERNOON_OPEN:
        return False
    
    if MARKET_OPEN <= current_time < MORNING_CLOSE:
        return True
    
    if AFTERNOON_OPEN <= current_time < MARKET_CLOSE:
        return True
    
    return False


def get_next_trading_time():
    """获取下一个交易时间"""
    tz = pytz.timezone('Asia/Shanghai')
    now = datetime.now(tz)
    
    if now.weekday() >= 5:
        # 周末，下周一 9:30
        days_to_monday = 7 - now.weekday()
        next_monday = now.replace(hour=9, minute=30, second=0, microsecond=0) + timedelta(days=days_to_monday)
        return next_monday
    
    current_time = now.time()
    
    if current_time >= MARKET_CLOSE:
        # 今天已收盘，明天 9:30
        tomorrow = now + timedelta(days=1)
        if tomorrow.weekday() >= 5:
            days_to_monday = 7 - tomorrow.weekday()
            tomorrow += timedelta(days=days_to_monday)
        return tomorrow.replace(hour=9, minute=30, second=0, microsecond=0)
    
    if MORNING_CLOSE <= current_time < AFTERNOON_OPEN:
        # 午休时间，下午 13:00
        return now.replace(hour=13, minute=0, second=0, microsecond=0)
    
    if current_time < MARKET_OPEN:
        # 还没开盘，今天 9:30
        return now.replace(hour=9, minute=30, second=0, microsecond=0)
    
    return None


def get_stock_info(stock_code):
    """获取股票实时行情"""
    try:
        df = ak.stock_zh_a_spot_em()
        stock_data = df[df['代码'] == stock_code]
        
        if stock_data.empty:
            return None
        
        row = stock_data.iloc[0]
        return {
            'code': stock_code,
            'name': row.get('名称', '未知'),
            'price': float(row.get('最新价', 0)),
            'change_pct': float(row.get('涨跌幅', 0)),
            'change': float(row.get('涨跌额', 0)),
            'volume': float(row.get('成交量', 0)),
            'amount': float(row.get('成交额', 0)),
            'high': float(row.get('最高', 0)),
            'low': float(row.get('最低', 0)),
            'open': float(row.get('今开', 0)),
            'prev_close': float(row.get('昨收', 0)),
            'timestamp': datetime.now().isoformat(),
        }
    except Exception as e:
        log(f"获取 {stock_code} 行情失败：{e}")
        return None


def check_alert_conditions(stock_data, config, state):
    """检查是否满足推送条件（避免重复推送）"""
    alerts = []
    
    if stock_data is None:
        return alerts
    
    code = stock_data['code']
    last_alert = state.get('last_alert', {}).get(code, {})
    
    # 涨跌幅预警
    threshold = config.get('price_change_threshold', 3.0)
    if abs(stock_data['change_pct']) >= threshold:
        # 避免重复推送：上次推送后，涨跌幅变化超过 1% 才再次推送
        last_change = last_alert.get('change_pct', 999)
        if abs(stock_data['change_pct'] - last_change) >= 1.0 or not last_alert:
            direction = "📈" if stock_data['change_pct'] > 0 else "📉"
            alerts.append({
                'type': 'price_change',
                'code': code,
                'message': f"{direction} {stock_data['name']}({stock_data['code']}) "
                          f"涨跌幅：{stock_data['change_pct']:+.2f}% "
                          f"现价：{stock_data['price']:.2f}"
            })
            # 更新状态
            state.setdefault('last_alert', {})[code] = {
                'change_pct': stock_data['change_pct'],
                'time': datetime.now().isoformat()
            }
    
    return alerts


def send_qq_message(message, openid):
    """发送 QQ 消息（通过 cron 工具）"""
    from datetime import datetime as dt
    current_ms = int(dt.now().timestamp() * 1000)
    
    cron_payload = {
        "action": "add",
        "job": {
            "name": f"股票预警_{dt.now().strftime('%H%M%S')}",
            "schedule": {
                "kind": "at",
                "atMs": current_ms + 1000
            },
            "sessionTarget": "isolated",
            "wakeMode": "now",
            "deleteAfterRun": True,
            "payload": {
                "kind": "agentTurn",
                "message": f"[直接输出] {message}",
                "deliver": True,
                "channel": "qqbot",
                "to": openid
            }
        }
    }
    
    temp_file = Path(__file__).parent / "cron_request.json"
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(cron_payload, f, ensure_ascii=False, indent=2)
    
    return True


def log(message):
    """日志记录"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_msg = f"[{timestamp}] {message}"
    print(log_msg)
    
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(log_msg + '\n')


def monitor_once(config, state):
    """执行一次监控"""
    alerts = []
    
    for stock_code in config.get('stocks', []):
        stock_data = get_stock_info(stock_code)
        if stock_data:
            stock_alerts = check_alert_conditions(stock_data, config, state)
            alerts.extend(stock_alerts)
    
    if alerts:
        openid = config.get('qqbot_openid', '')
        if openid and openid != "请替换为你的 QQ openid":
            for alert in alerts:
                send_qq_message(alert['message'], openid)
                log(f"推送预警：{alert['message']}")
        else:
            log(f"未配置 QQ openid，预警：{[a['message'] for a in alerts]}")
    
    return alerts


def main_loop():
    """主循环 - 每 30 秒检查一次"""
    config = load_config()
    state = load_state()
    
    log("=" * 50)
    log("🚀 A 股盯盘程序启动（高频监控版）")
    log(f"📊 监控股票数：{len(config.get('stocks', []))}")
    log(f"⚡ 涨跌幅阈值：{config.get('price_change_threshold', 3.0)}%")
    log(f"⏱️  监控间隔：{CHECK_INTERVAL}秒")
    log("=" * 50)
    
    try:
        while True:
            if is_trading_time():
                log("📈 交易时间，执行监控...")
                alerts = monitor_once(config, state)
                if alerts:
                    log(f"✅ 发现 {len(alerts)} 条预警")
                save_state(state)
            else:
                next_time = get_next_trading_time()
                if next_time:
                    log(f"💤 非交易时间，下次监控：{next_time.strftime('%Y-%m-%d %H:%M:%S')}")
                else:
                    log("💤 非交易时间")
            
            # 等待 30 秒
            log(f"⏳ {CHECK_INTERVAL}秒后再次检查...")
            time_module.sleep(CHECK_INTERVAL)
    
    except KeyboardInterrupt:
        log("\n👋 用户中断，程序退出")
    except Exception as e:
        log(f"❌ 程序异常：{e}")
        raise


def main():
    """主函数（单次运行）"""
    config = load_config()
    state = load_state()
    
    log("=" * 50)
    log("A 股盯盘程序启动（单次运行）")
    
    if is_trading_time():
        log("当前在交易时间内，执行监控")
        alerts = monitor_once(config, state)
        save_state(state)
        log(f"本次监控发现 {len(alerts)} 条预警")
    else:
        log("当前不在交易时间，跳过监控")
        now = datetime.now(pytz.timezone('Asia/Shanghai'))
        log(f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')} (星期{['一','二','三','四','五','六','日'][now.weekday()]})")
        next_time = get_next_trading_time()
        if next_time:
            log(f"下次监控：{next_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    log("=" * 50)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--loop":
        main_loop()
    else:
        main()

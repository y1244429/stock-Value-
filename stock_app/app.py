#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票分析独立应用
专门用于股票分析和投资建议，与黄金预测完全分离
"""

from flask import Flask, render_template, request, jsonify
from stock_analyzer import StockAnalyzer
import logging
import sys
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('stock_app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# 全局股票分析器实例
STOCK_ANALYZER = None

def get_stock_analyzer():
    """获取股票分析器实例"""
    global STOCK_ANALYZER
    if STOCK_ANALYZER is None:
        logger.info("初始化股票分析器...")
        STOCK_ANALYZER = StockAnalyzer()
    return STOCK_ANALYZER

@app.route('/')
def index():
    """股票分析主页"""
    return render_template('stock_analysis.html')

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        'status': 'healthy',
        'service': '股票分析服务',
        'timestamp': datetime.now().isoformat(),
        'port': 5002
    })

@app.route('/api/stock/analyze', methods=['POST'])
def analyze_stock():
    """股票分析API"""
    try:
        analyzer = get_stock_analyzer()
        data = request.get_json()
        stock_code = data.get('stock_code', '').strip()
        
        if not stock_code:
            return jsonify({'error': '请提供股票代码'})
        
        logger.info(f"开始分析股票: {stock_code}")
        
        # 执行完整的股票分析
        result = analyzer.analyze_stock(stock_code)
        
        logger.info(f"股票分析完成: {stock_code}")
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"股票分析失败: {e}", exc_info=True)
        return jsonify({'error': str(e)})

@app.route('/api/stock/refresh', methods=['POST'])
def refresh_data():
    """刷新数据缓存"""
    try:
        analyzer = get_stock_analyzer()
        analyzer.clear_cache()
        return jsonify({'status': 'success', 'message': '数据已刷新'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': '页面不存在'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': '服务器内部错误'}), 500

if __name__ == '__main__':
    print("=" * 60)
    print("🎯 股票分析服务启动中...")
    print("=" * 60)
    print(f"📊 股票分析系统")
    print(f"🌐 访问地址: http://127.0.0.1:5002")
    print(f"⏰ 启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 启动应用
    app.run(host='127.0.0.1', port=5002, debug=True)

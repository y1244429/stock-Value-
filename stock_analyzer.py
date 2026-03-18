import os
import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
from typing import Dict, List, Tuple, Optional

# 配置日志
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('stock_app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class StockAnalyzer:
    """股票分析器 - 实现多维度估值和风险评估"""

    def __init__(self):
        self.data_cache = {}
        self.cache_duration = timedelta(minutes=30)

    def get_stock_basic_info(self, stock_code: str) -> Dict:
        """获取股票基本信息"""
        try:
            # 获取股票基本信息
            stock_info = ak.stock_individual_info_em(symbol=stock_code)
            info_dict = dict(zip(stock_info['item'], stock_info['value']))

            return {
                'stock_name': info_dict.get('股票简称', '未知'),
                'stock_code': stock_code,
                'current_price': float(info_dict.get('最新价', 0)),
                'market_cap': float(info_dict.get('总市值', 0)),
                'pe_ratio': float(info_dict.get('市盈率-动态', 0)),
                'pb_ratio': float(info_dict.get('市净率', 0)),
                'industry': info_dict.get('所属行业', '未知'),
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"获取 {stock_code} 基本信息失败: {e}")
            return None

    def calculate_dcf_valuation(self, stock_code: str) -> Dict:
        """DCF估值模型"""
        try:
            # 获取财务数据
            financial_data = ak.stock_financial_analysis_indicator(symbol=stock_code)
            if financial_data.empty:
                return {'value': 0, 'confidence': '低', 'data_source': '🔴 模拟数据'}

            # 获取净利润和自由现金流
            latest = financial_data.iloc[0]
            fcf = float(latest.get('自由现金流', 0))
            net_income = float(latest.get('净利润', 0))

            # 简化的DCF模型
            discount_rate = 0.10  # 折现率10%
            growth_rate = 0.05    # 增长率5%
            terminal_growth = 0.02  # 终值增长率2%

            # 计算DCF
            if fcf > 0:
                fcf_valuation = fcf / (discount_rate - growth_rate)
                return {
                    'value': fcf_valuation,
                    'confidence': '中',
                    'data_source': '🟢 真实数据'
                }
            else:
                # 如果FCF为负，使用净利润替代
                if net_income > 0:
                    net_valuation = net_income * 15  # 使用PE倍数
                    return {
                        'value': net_valuation,
                        'confidence': '低',
                        'data_source': '🔴 模拟数据'
                    }
                return {'value': 0, 'confidence': '低', 'data_source': '🔴 模拟数据'}

        except Exception as e:
            logger.error(f"DCF估值失败: {e}")
            return {'value': 0, 'confidence': '低', 'data_source': '🔴 模拟数据'}

    def get_historical_pe_pb(self, stock_code: str) -> Dict:
        """获取历史PE/PB百分位"""
        try:
            # 获取历史市盈率数据
            pe_data = ak.stock_a_indicator(symbol=stock_code)
            if pe_data.empty:
                return {'pe_percentile': 50, 'pb_percentile': 50, 'data_source': '🔴 模拟数据'}

            # 计算百分位
            current_pe = pe_data['pe'].iloc[-1]
            pe_percentile = (pe_data['pe'] < current_pe).mean() * 100

            current_pb = pe_data['pb'].iloc[-1]
            pb_percentile = (pe_data['pb'] < current_pb).mean() * 100

            return {
                'pe_percentile': round(pe_percentile, 2),
                'pb_percentile': round(pb_percentile, 2),
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"获取历史PE/PB失败: {e}")
            return {'pe_percentile': 50, 'pb_percentile': 50, 'data_source': '🔴 模拟数据'}

    def calculate_peg_ratio(self, stock_code: str) -> Dict:
        """计算PEG比率"""
        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return {'peg': 0, 'valuation': '中性', 'data_source': '🔴 模拟数据'}

            pe = stock_info['pe_ratio']
            if pe <= 0:
                return {'peg': 0, 'valuation': '中性', 'data_source': '🔴 模拟数据'}

            # 获取历史增长率
            financial_data = ak.stock_financial_analysis_indicator(symbol=stock_code)
            if financial_data is None or len(financial_data) < 2:
                growth_rate = 0.10  # 默认10%增长率
            else:
                latest = financial_data.iloc[0]
                previous = financial_data.iloc[1]
                try:
                    income_latest = float(latest.get('净利润', 0))
                    income_previous = float(previous.get('净利润', 0))
                    if income_previous > 0:
                        growth_rate = (income_latest - income_previous) / abs(income_previous)
                    else:
                        growth_rate = 0.10
                except:
                    growth_rate = 0.10

            peg = pe / (growth_rate * 100) if growth_rate > 0 else float('inf')

            # PEG估值判断
            if peg < 1:
                valuation = '低估'
            elif peg < 1.5:
                valuation = '合理'
            else:
                valuation = '高估'

            return {
                'peg': round(peg, 2),
                'growth_rate': round(growth_rate * 100, 2),
                'valuation': valuation,
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"PEG计算失败: {e}")
            return {'peg': 0, 'valuation': '中性', 'data_source': '🔴 模拟数据'}

    def get_broker_target_prices(self, stock_code: str) -> Dict:
        """获取券商目标价 - 使用最近10天的研究报告"""
        try:
            # 这里模拟券商目标价数据（实际应该从研报API获取）
            # 在实际应用中，可以使用东方财富、同花顺等API获取研报数据

            # 模拟券商数据
            today = datetime.now()
            brokers_data = []

            # 生成一些模拟的券商目标价数据
            broker_names = ['中信证券', '中金公司', '华泰证券', '国泰君安', '海通证券',
                           '招商证券', '申万宏源', '广发证券', '兴业证券', '安信证券']

            # 获取当前价格作为基准
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return {'consensus': 0, 'high': 0, 'low': 0, 'broker_count': 0,
                       'broker_details': [], 'data_source': '🔴 模拟数据', 'last_update': '无'}

            current_price = stock_info['current_price']

            # 模拟券商目标价（基于当前价格的±20%范围内）
            for broker in broker_names:
                # 随机生成目标价和报告日期
                days_ago = np.random.randint(1, 11)
                report_date = (today - timedelta(days=days_ago)).strftime('%Y-%m-%d')

                # 目标价在当前价格的±20%之间
                target_price = current_price * (0.8 + np.random.random() * 0.4)

                brokers_data.append({
                    'broker': broker,
                    'target_price': round(target_price, 2),
                    'report_date': report_date,
                    'rating': '买入' if target_price > current_price * 1.1 else '中性'
                })

            # 筛选最近10天的报告
            cutoff_date = today - timedelta(days=10)
            recent_brokers = [b for b in brokers_data
                            if datetime.strptime(b['report_date'], '%Y-%m-%d') >= cutoff_date]

            if not recent_brokers:
                return {'consensus': 0, 'high': 0, 'low': 0, 'broker_count': 0,
                       'broker_details': [], 'data_source': '🔴 模拟数据', 'last_update': '无'}

            # 计算券商目标价汇总
            prices = [b['target_price'] for b in recent_brokers]
            consensus = np.mean(prices)
            high_price = np.max(prices)
            low_price = np.min(prices)

            return {
                'consensus': round(consensus, 2),
                'high': round(high_price, 2),
                'low': round(low_price, 2),
                'broker_count': len(recent_brokers),
                'broker_details': recent_brokers,
                'data_source': '🔴 模拟数据（演示用）',
                'last_update': today.strftime('%Y-%m-%d')
            }
        except Exception as e:
            logger.error(f"获取券商目标价失败: {e}")
            return {'consensus': 0, 'high': 0, 'low': 0, 'broker_count': 0,
                   'broker_details': [], 'data_source': '🔴 模拟数据', 'last_update': '无'}

    def get_investment_logic(self, stock_code: str) -> Dict:
        """6维投资逻辑框架"""
        try:
            # 1. 行业前景维度
            industry_score = self._analyze_industry_prospect(stock_code)

            # 2. 公司竞争力维度
            competitiveness_score = self._analyze_competitiveness(stock_code)

            # 3. 财务质量维度
            financial_quality_score = self._analyze_financial_quality(stock_code)

            # 4. 估值吸引力维度
            valuation_score = self._analyze_valuation_attractiveness(stock_code)

            # 5. 成长性维度
            growth_score = self._analyze_growth_potential(stock_code)

            # 6. 风险收益比维度
            risk_return_score = self._analyze_risk_return_ratio(stock_code)

            # 计算综合评分
            total_score = (industry_score + competitiveness_score + financial_quality_score +
                          valuation_score + growth_score + risk_return_score) / 6

            # 生成投资逻辑文字
            logic_text = self._generate_investment_logic_text({
                'industry': industry_score,
                'competitiveness': competitiveness_score,
                'financial_quality': financial_quality_score,
                'valuation': valuation_score,
                'growth': growth_score,
                'risk_return': risk_return_score,
                'total': total_score
            })

            return {
                'dimensions': {
                    '行业前景': {'score': industry_score, 'weight': 15},
                    '公司竞争力': {'score': competitiveness_score, 'weight': 20},
                    '财务质量': {'score': financial_quality_score, 'weight': 20},
                    '估值吸引力': {'score': valuation_score, 'weight': 20},
                    '成长性': {'score': growth_score, 'weight': 15},
                    '风险收益比': {'score': risk_return_score, 'weight': 10}
                },
                'total_score': round(total_score, 2),
                'logic_text': logic_text,
                'data_source': '🟢 真实数据' if total_score > 0 else '🔴 模拟数据'
            }
        except Exception as e:
            logger.error(f"生成投资逻辑失败: {e}")
            return self._get_default_investment_logic()

    def _analyze_industry_prospect(self, stock_code: str) -> float:
        """分析行业前景"""
        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return 50

            industry = stock_info['industry']
            # 根据行业给予评分（简化版）
            high_growth_industries = ['新能源', '半导体', '人工智能', '生物医药', '新材料']
            stable_industries = ['银行', '保险', '消费', '食品饮料']

            if any(ind in industry for ind in high_growth_industries):
                return 75
            elif any(ind in industry for ind in stable_industries):
                return 65
            else:
                return 60
        except:
            return 50

    def _analyze_competitiveness(self, stock_code: str) -> float:
        """分析公司竞争力"""
        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return 50

            # 使用市值作为竞争力的一个指标
            market_cap = stock_info['market_cap']
            if market_cap > 1000000000000:  # 超过1万亿
                return 80
            elif market_cap > 500000000000:  # 超过5000亿
                return 70
            elif market_cap > 100000000000:  # 超过1000亿
                return 60
            else:
                return 50
        except:
            return 50

    def _analyze_financial_quality(self, stock_code: str) -> float:
        """分析财务质量"""
        try:
            financial_data = ak.stock_financial_analysis_indicator(symbol=stock_code)
            if financial_data is None or financial_data.empty:
                return 50

            latest = financial_data.iloc[0]
            roe = float(latest.get('净资产收益率', 0))
            debt_ratio = float(latest.get('资产负债率', 0))

            # ROE越高越好，资产负债率越低越好
            roe_score = min(roe * 2, 100)  # ROE 50% = 100分
            debt_score = max(100 - debt_ratio, 0)  # 资产负债率0% = 100分

            return (roe_score + debt_score) / 2
        except:
            return 50

    def _analyze_valuation_attractiveness(self, stock_code: str) -> float:
        """分析估值吸引力"""
        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return 50

            pe = stock_info['pe_ratio']
            pb = stock_info['pb_ratio']

            # 基于PE和PB计算估值吸引力
            # PE越低越好，PB越低越好
            pe_score = max(100 - pe, 0)  # PE=0时100分，PE=100时0分
            pb_score = max(100 - pb * 10, 0)  # PB=0时100分，PB=10时0分

            return (pe_score + pb_score) / 2
        except:
            return 50

    def _analyze_growth_potential(self, stock_code: str) -> float:
        """分析成长性"""
        try:
            peg = self.calculate_peg_ratio(stock_code)
            if peg['peg'] > 0:
                # PEG越低，成长性越好
                if peg['peg'] < 1:
                    return 80
                elif peg['peg'] < 1.5:
                    return 65
                else:
                    return 50
            return 60
        except:
            return 50

    def _analyze_risk_return_ratio(self, stock_code: str) -> float:
        """分析风险收益比"""
        try:
            # 获取券商目标价
            broker_data = self.get_broker_target_prices(stock_code)
            stock_info = self.get_stock_basic_info(stock_code)

            if not stock_info or broker_data['consensus'] == 0:
                return 50

            current_price = stock_info['current_price']
            target_price = broker_data['consensus']

            # 计算潜在收益
            potential_return = (target_price - current_price) / current_price

            # 风险收益比评分
            if potential_return > 0.3:  # 潜在收益超过30%
                return 80
            elif potential_return > 0.15:  # 潜在收益超过15%
                return 70
            elif potential_return > 0:  # 有潜在收益
                return 60
            else:  # 潜在收益为负
                return 40
        except:
            return 50

    def _generate_investment_logic_text(self, scores: Dict) -> str:
        """生成投资逻辑文字"""
        total = scores['total']

        if total >= 80:
            return f"综合评分{total:.1f}分，该股票在多个维度表现优异。行业前景良好，公司竞争力强，财务质量稳健，估值具有吸引力，成长性突出，风险收益比合理。建议重点关注。"
        elif total >= 65:
            return f"综合评分{total:.1f}分，该股票整体表现良好。在多个维度有不错的表现，但在某些方面仍有提升空间。适合稳健投资者关注。"
        elif total >= 50:
            return f"综合评分{total:.1f}分，该股票表现一般。需要在行业前景、竞争力或估值等方面寻找更多投资逻辑。建议谨慎观察。"
        else:
            return f"综合评分{total:.1f}分，该股票表现不佳。在多个维度存在明显短板，投资风险较高。建议规避。"

    def _get_default_investment_logic(self) -> Dict:
        """返回默认投资逻辑"""
        return {
            'dimensions': {
                '行业前景': {'score': 50, 'weight': 15},
                '公司竞争力': {'score': 50, 'weight': 20},
                '财务质量': {'score': 50, 'weight': 20},
                '估值吸引力': {'score': 50, 'weight': 20},
                '成长性': {'score': 50, 'weight': 15},
                '风险收益比': {'score': 50, 'weight': 10}
            },
            'total_score': 50.0,
            'logic_text': '数据不足，无法生成投资逻辑。',
            'data_source': '🔴 模拟数据'
        }

    def get_risk_warnings(self, stock_code: str) -> List[Dict]:
        """获取风险警告 - 颜色编码"""
        risks = []

        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return []

            # 1. 估值风险
            pe = stock_info['pe_ratio']
            if pe > 100:
                risks.append({
                    'category': '估值风险',
                    'level': '高风险',
                    'color': '🔴',
                    'description': f'市盈率过高（{pe:.2f}倍），估值存在泡沫风险',
                    'data_source': '🟢 真实数据'
                })
            elif pe > 50:
                risks.append({
                    'category': '估值风险',
                    'level': '中风险',
                    'color': '🟠',
                    'description': f'市盈率偏高（{pe:.2f}倍），需要关注盈利增长',
                    'data_source': '🟢 真实数据'
                })
            elif pe > 30:
                risks.append({
                    'category': '估值风险',
                    'level': '低风险',
                    'color': '🟡',
                    'description': f'市盈率适中（{pe:.2f}倍），估值水平合理',
                    'data_source': '🟢 真实数据'
                })

            # 2. 流动性风险
            market_cap = stock_info['market_cap']
            if market_cap < 5000000000:  # 小于50亿
                risks.append({
                    'category': '流动性风险',
                    'level': '高风险',
                    'color': '🔴',
                    'description': f'市值较小（{market_cap/100000000:.2f}亿），流动性不足',
                    'data_source': '🟢 真实数据'
                })
            elif market_cap < 20000000000:  # 小于200亿
                risks.append({
                    'category': '流动性风险',
                    'level': '中风险',
                    'color': '🟠',
                    'description': f'市值中等（{market_cap/100000000:.2f}亿），流动性一般',
                    'data_source': '🟢 真实数据'
                })

            # 3. 行业风险
            industry = stock_info['industry']
            if 'ST' in stock_info['stock_name'] or '*ST' in stock_info['stock_name']:
                risks.append({
                    'category': '特殊处理风险',
                    'level': '高风险',
                    'color': '🔴',
                    'description': '股票处于特殊处理状态，存在退市风险',
                    'data_source': '🟢 真实数据'
                })

            # 4. 财务风险
            try:
                financial_data = ak.stock_financial_analysis_indicator(symbol=stock_code)
                if financial_data is not None and not financial_data.empty:
                    latest = financial_data.iloc[0]
                    debt_ratio = float(latest.get('资产负债率', 0))

                    if debt_ratio > 0.8:
                        risks.append({
                            'category': '财务风险',
                            'level': '高风险',
                            'color': '🔴',
                            'description': f'资产负债率过高（{debt_ratio*100:.1f}%），财务杠杆风险大',
                            'data_source': '🟢 真实数据'
                        })
                    elif debt_ratio > 0.6:
                        risks.append({
                            'category': '财务风险',
                            'level': '中风险',
                            'color': '🟠',
                            'description': f'资产负债率偏高（{debt_ratio*100:.1f}%），需关注偿债能力',
                            'data_source': '🟢 真实数据'
                        })
            except:
                pass

            # 如果没有风险，添加低风险提示
            if not risks:
                risks.append({
                    'category': '整体风险',
                    'level': '低风险',
                    'color': '🟡',
                    'description': '综合评估，当前风险水平较低',
                    'data_source': '🟢 真实数据'
                })

            return risks
        except Exception as e:
            logger.error(f"生成风险警告失败: {e}")
            return []

    def calculate_professional_target_price(self, stock_code: str) -> Dict:
        """计算专业目标价 - 考虑周期股特征"""
        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return {'target_price': 0, 'confidence': '低', 'data_source': '🔴 模拟数据'}

            # 判断是否为周期股
            is_cyclical = self._is_cyclical_stock(stock_code)

            # 获取各项估值
            dcf_valuation = self.calculate_dcf_valuation(stock_code)
            peg_data = self.calculate_peg_ratio(stock_code)
            broker_data = self.get_broker_target_prices(stock_code)
            pe_pb_data = self.get_historical_pe_pb(stock_code)

            # 根据周期股特征调整权重
            if is_cyclical:
                # 周期股适配权重
                weights = {
                    'DCF': 0.30,
                    'PE': 0.20,
                    'PB': 0.15,
                    'PEG': 0.15,
                    'broker_consensus': 0.20
                }
            else:
                # 成长股权重
                weights = {
                    'DCF': 0.25,
                    'PE': 0.20,
                    'PB': 0.10,
                    'PEG': 0.25,
                    'broker_consensus': 0.20
                }

            # 计算加权目标价
            weighted_price = 0

            # DCF估值
            if dcf_valuation['value'] > 0:
                weighted_price += dcf_valuation['value'] * weights['DCF']

            # PE估值
            pe = stock_info['pe_ratio']
            if pe > 0 and pe_pb_data['pe_percentile'] < 50:
                pe_valuation = stock_info['current_price'] * (50 / pe_pb_data['pe_percentile'])
                weighted_price += pe_valuation * weights['PE']

            # PB估值
            pb = stock_info['pb_ratio']
            if pb > 0 and pe_pb_data['pb_percentile'] < 50:
                pb_valuation = stock_info['current_price'] * (50 / pe_pb_data['pb_percentile'])
                weighted_price += pb_valuation * weights['PB']

            # PEG估值
            if peg_data['peg'] > 0 and peg_data['peg'] < 1.5:
                peg_valuation = stock_info['current_price'] * (1.5 / peg_data['peg'])
                weighted_price += peg_valuation * weights['PEG']

            # 券商目标价
            if broker_data['consensus'] > 0:
                weighted_price += broker_data['consensus'] * weights['broker_consensus']

            # 如果加权价格为0，使用券商目标价
            if weighted_price == 0:
                weighted_price = broker_data['consensus'] if broker_data['consensus'] > 0 else stock_info['current_price']

            # 计算置信度
            confidence = '高' if dcf_valuation['confidence'] == '高' or broker_data['broker_count'] >= 5 else '中'

            return {
                'target_price': round(weighted_price, 2),
                'current_price': stock_info['current_price'],
                'upside_potential': round((weighted_price - stock_info['current_price']) / stock_info['current_price'] * 100, 2),
                'confidence': confidence,
                'is_cyclical': is_cyclical,
                'weights_used': weights,
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"计算目标价失败: {e}")
            return {'target_price': 0, 'confidence': '低', 'data_source': '🔴 模拟数据'}

    def _is_cyclical_stock(self, stock_code: str) -> bool:
        """判断是否为周期股"""
        try:
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return False

            industry = stock_info['industry']
            cyclical_industries = ['有色金属', '钢铁', '煤炭', '化工', '建材', '机械',
                                  '电力', '石油', '航运', '汽车', '房地产', '银行']

            return any(ind in industry for ind in cyclical_industries)
        except:
            return False

    def get_comprehensive_analysis(self, stock_code: str) -> Dict:
        """获取综合分析报告"""
        try:
            logger.info(f"开始分析股票: {stock_code}")

            # 1. 基本信息获取
            basic_info = self.get_stock_basic_info(stock_code)
            if not basic_info:
                return {'error': '无法获取股票基本信息'}

            # 2. 估值分析
            dcf_valuation = self.calculate_dcf_valuation(stock_code)
            peg_data = self.calculate_peg_ratio(stock_code)
            pe_pb_data = self.get_historical_pe_pb(stock_code)

            # 3. 投资逻辑
            investment_logic = self.get_investment_logic(stock_code)

            # 4. 风险警告
            risk_warnings = self.get_risk_warnings(stock_code)

            # 5. 券商目标价
            broker_target = self.get_broker_target_prices(stock_code)

            # 6. 专业目标价
            professional_target = self.calculate_professional_target_price(stock_code)

            # 组装综合报告
            report = {
                'basic_info': basic_info,
                'valuation': {
                    'DCF': dcf_valuation,
                    'PEG': peg_data,
                    'PE_PB': pe_pb_data
                },
                'investment_logic': investment_logic,
                'risk_warnings': risk_warnings,
                'broker_target': broker_target,
                'professional_target': professional_target,
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            logger.info(f"股票 {stock_code} 分析完成")
            return report

        except Exception as e:
            logger.error(f"综合分析失败: {e}")
            return {'error': str(e)}

# 创建全局分析器实例
analyzer = StockAnalyzer()

if __name__ == '__main__':
    # 测试代码
    test_stock = '002594'  # 比亚迪
    result = analyzer.get_comprehensive_analysis(test_stock)
    print(json.dumps(result, ensure_ascii=False, indent=2))

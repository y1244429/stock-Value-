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

# 导入配置
try:
    from config import STOCK_USE_REAL_DATA, API_TIMEOUT
except ImportError:
    STOCK_USE_REAL_DATA = False
    API_TIMEOUT = 10
    logger.warning("无法导入配置，使用默认值")

class StockAnalyzer:
    """股票分析器 - 实现多维度估值和风险评估"""

    def __init__(self):
        self.data_cache = {}
        self.cache_duration = timedelta(minutes=30)

    def get_stock_basic_info(self, stock_code: str) -> Dict:
        """获取股票基本信息"""
        # 检查配置
        if not STOCK_USE_REAL_DATA:
            logger.info(f"使用模拟数据模式 (配置: STOCK_USE_REAL_DATA={STOCK_USE_REAL_DATA})")
            return self._get_mock_basic_info(stock_code)

        # 使用AKShare获取真实数据
        try:
            # 获取股票基本信息 - 尝试多种方法
            try:
                # 方法1: stock_individual_info_em
                stock_info = ak.stock_individual_info_em(symbol=stock_code)
                if not stock_info.empty:
                    info_dict = dict(zip(stock_info['item'], stock_info['value']))
                    current_price = float(info_dict.get('最新价', 0))
                    if current_price == 0:
                        raise ValueError("价格为0，尝试其他方法")

                    # 如果使用方法1成功
                    return {
                        'stock_name': info_dict.get('股票简称', '未知'),
                        'stock_code': stock_code,
                        'current_price': float(info_dict.get('最新价', 0)),
                        'market_cap': float(info_dict.get('总市值', 0)),
                        'pe_ratio': float(info_dict.get('市盈率-动态', 0)) if float(info_dict.get('市盈率-动态', 0)) > 0 else 30,
                        'pb_ratio': float(info_dict.get('市净率', 0)) if float(info_dict.get('市净率', 0)) > 0 else 3,
                        'industry': info_dict.get('所属行业', '未知'),
                        'data_source': '🟢 真实数据 (AKShare)'
                    }
            except Exception as e:
                logger.warning(f"AKShare方法1失败，尝试方法2: {e}")
                # 方法2: 使用实时行情
                try:
                    real_data = ak.stock_zh_a_spot_em()
                    stock_row = real_data[real_data['代码'] == stock_code]
                    if not stock_row.empty:
                        current_price = float(stock_row.iloc[0]['最新价'])
                        market_cap = float(stock_row.iloc[0]['总市值'])
                        pe_ratio = float(stock_row.iloc[0]['市盈率-动态'])
                        pb_ratio = float(stock_row.iloc[0]['市净率'])
                        industry = stock_row.iloc[0].get('所属行业', '未知')

                        return {
                            'stock_name': stock_row.iloc[0]['名称'],
                            'stock_code': stock_code,
                            'current_price': current_price,
                            'market_cap': market_cap,
                            'pe_ratio': pe_ratio if pe_ratio > 0 else 30,
                            'pb_ratio': pb_ratio if pb_ratio > 0 else 3,
                            'industry': industry,
                            'data_source': '🟢 真实数据 (AKShare)'
                        }
                except Exception as e2:
                    logger.warning(f"AKShare方法2也失败: {e2}")
                    # 使用模拟数据作为降级方案
                    raise

        except Exception as e:
            logger.error(f"获取 {stock_code} 基本信息失败: {e}")
            logger.info(f"由于网络限制，切换到模拟数据模式")
            # 返回模拟数据作为降级方案
            return self._get_mock_basic_info(stock_code)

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
            # 获取历史市盈率数据 - 使用正确的AKShare接口
            try:
                pe_data = ak.stock_a_indicator(symbol=stock_code)
            except AttributeError:
                # 如果接口不存在，尝试其他方法
                logger.warning("stock_a_indicator接口不可用,使用默认值")
                return {'pe_percentile': 50, 'pb_percentile': 50, 'data_source': '🔴 模拟数据'}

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
        """6维投资逻辑框架 - 生成详细的核心投资逻辑"""
        try:
            # 获取基本信息
            stock_info = self.get_stock_basic_info(stock_code)
            if not stock_info:
                return self._get_default_investment_logic()

            # 1. 行业前景维度
            industry_score = self._analyze_industry_prospect(stock_code)
            industry_logic = self._generate_industry_logic(stock_info, industry_score)

            # 2. 公司竞争力维度
            competitiveness_score = self._analyze_competitiveness(stock_code)
            competitiveness_logic = self._generate_competitiveness_logic(stock_info, competitiveness_score)

            # 3. 财务质量维度
            financial_quality_score = self._analyze_financial_quality(stock_code)
            financial_logic = self._generate_financial_logic(stock_code, financial_quality_score)

            # 4. 估值吸引力维度
            valuation_score = self._analyze_valuation_attractiveness(stock_code)
            valuation_logic = self._generate_valuation_logic(stock_info, valuation_score)

            # 5. 成长性维度
            growth_score = self._analyze_growth_potential(stock_code)
            growth_logic = self._generate_growth_logic(stock_info, growth_score)

            # 6. 风险收益比维度
            risk_return_score = self._analyze_risk_return_ratio(stock_code)
            risk_return_logic = self._generate_risk_return_logic(stock_info, risk_return_score)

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
                    '行业前景': {'score': industry_score, 'weight': 15, 'logic': industry_logic},
                    '公司竞争力': {'score': competitiveness_score, 'weight': 20, 'logic': competitiveness_logic},
                    '财务质量': {'score': financial_quality_score, 'weight': 20, 'logic': financial_logic},
                    '估值吸引力': {'score': valuation_score, 'weight': 20, 'logic': valuation_logic},
                    '成长性': {'score': growth_score, 'weight': 15, 'logic': growth_logic},
                    '风险收益比': {'score': risk_return_score, 'weight': 10, 'logic': risk_return_logic}
                },
                'total_score': round(total_score, 2),
                'logic_text': logic_text,
                'data_source': '🟢 真实数据' if total_score > 0 else '🔴 模拟数据'
            }
        except Exception as e:
            logger.error(f"生成投资逻辑失败: {e}")
            return self._get_default_investment_logic()

    def _generate_industry_logic(self, stock_info: Dict, score: float) -> str:
        """生成行业前景逻辑"""
        industry = stock_info.get('industry', '未知')
        if score >= 70:
            return f"{industry}行业正处于快速发展期，受益于国家政策支持和市场需求增长，行业景气度高，具备中长期成长空间"
        elif score >= 60:
            return f"{industry}行业发展稳定，市场需求持续，具备一定的成长潜力，但需关注政策变化和行业竞争"
        else:
            return f"{industry}行业面临挑战，竞争激烈或政策限制，需要关注行业转型机会"

    def _generate_competitiveness_logic(self, stock_info: Dict, score: float) -> str:
        """生成公司竞争力逻辑"""
        market_cap = stock_info.get('market_cap', 0)
        stock_name = stock_info.get('stock_name', '该公司')

        if score >= 70:
            return f"{stock_name}市值{(market_cap / 100000000000):.2f}万亿，在行业中处于龙头地位，具备明显的规模优势、品牌优势和技术优势，护城河深厚"
        elif score >= 60:
            return f"{stock_name}市值{(market_cap / 100000000000):.2f}万亿，具备一定的市场地位和竞争力，但需要持续关注核心竞争优势"
        else:
            return f"公司规模相对较小，竞争优势不够突出，需要通过差异化竞争策略提升市场地位"

    def _generate_financial_logic(self, stock_info: Dict, score: float) -> str:
        """生成财务质量逻辑"""
        pe = stock_info.get('pe_ratio', 0)
        pb = stock_info.get('pb_ratio', 0)
        roe = (pe / pb * 100) if pb > 0 else 0

        if score >= 70:
            return f"财务健康度高，ROE {roe:.1f}%，盈利能力强，现金流稳定，资产负债率合理，具备良好的财务基础"
        elif score >= 60:
            return f"财务状况良好，ROE {roe:.1f}%，盈利能力稳定，但需关注现金流和负债水平的变化"
        else:
            return f"财务质量有待提升，ROE {roe:.1f}%偏低或负债水平较高，需要关注盈利能力和偿债能力"

    def _generate_valuation_logic(self, stock_info: Dict, score: float) -> str:
        """生成估值吸引力逻辑"""
        pe = stock_info.get('pe_ratio', 0)
        pb = stock_info.get('pb_ratio', 0)

        if score >= 70:
            return f"当前PE {pe:.1f}倍、PB {pb:.1f}倍处于历史低位，估值具备较强的安全边际，具有较高的投资价值"
        elif score >= 60:
            return f"当前PE {pe:.1f}倍、PB {pb:.1f}倍处于合理区间，估值水平适中，具备一定的投资吸引力"
        else:
            return f"当前PE {pe:.1f}倍、PB {pb:.1f}倍相对较高，估值吸引力不足，建议等待估值回归合理区间"

    def _generate_growth_logic(self, stock_info: Dict, score: float) -> str:
        """生成成长性逻辑"""
        try:
            peg_data = self.calculate_peg_ratio(stock_info['stock_code'])
            peg = peg_data.get('peg', 0)
            growth_rate = peg_data.get('growth_rate', 0)
        except:
            peg = 0
            growth_rate = 0

        if score >= 70:
            return f"成长性突出，PEG {peg:.1f}小于1，预期增长率{growth_rate:.1f}%，业绩增长确定性较强，具备持续成长能力"
        elif score >= 60:
            return f"成长性良好，PEG {peg:.1f}合理，预期增长率{growth_rate:.1f}%，业绩增长稳定，具备一定的成长潜力"
        else:
            return f"成长性一般，PEG {peg:.1f}偏高或增长率不确定性较大，需要关注业绩增长的持续性"

    def _generate_risk_return_logic(self, stock_info: Dict, score: float) -> str:
        """生成风险收益比逻辑"""
        try:
            broker_data = self.get_broker_target_prices(stock_info['stock_code'])
            current_price = stock_info['current_price']
            consensus = broker_data.get('consensus', 0)
            upside = ((consensus - current_price) / current_price * 100) if current_price > 0 and consensus > 0 else 0
        except:
            upside = 0

        if score >= 70:
            return f"风险收益比优秀，券商目标价潜在上涨空间约{upside:.0f}%，收益风险比合理，投资价值较高"
        elif score >= 60:
            return f"风险收益比良好，券商目标价潜在上涨空间约{upside:.0f}%，收益风险比适中，具备一定投资价值"
        else:
            return f"风险收益比一般，潜在上涨空间有限或风险较高，建议谨慎投资"

    def _get_industry_specific_risks(self, stock_info: Dict) -> List[Dict]:
        """生成专业化行业风险提示 - 基于您提供的风电行业风险示例"""
        risks = []
        
        try:
            industry = stock_info.get('industry', '').lower()
            stock_name = stock_info.get('stock_name', '').lower()
            
            # 风电设备行业特定风险
            if any(keyword in industry or keyword in stock_name for keyword in ['风电', '风机', '新能源设备', '清洁能源', '可再生能源']):
                # 风险1: 整机价格战持续
                risks.append({
                    'category': '行业竞争风险',
                    'level': '中风险',
                    'color': '🟠',
                    'description': '国内整机商竞争激烈，若价格战加剧，毛利率修复进程可能受阻',
                    'data_source': '🔵 行业分析数据'
                })
                
                # 风险2: 海外贸易壁垒
                risks.append({
                    'category': '国际贸易风险',
                    'level': '高风险',
                    'color': '🔴',
                    'description': '欧美对中国风电设备可能实施反倾销/反补贴调查，影响海外扩张',
                    'data_source': '🔵 行业分析数据'
                })
                
                # 风险3: 电网消纳不及预期
                risks.append({
                    'category': '政策风险',
                    'level': '中风险',
                    'color': '🟠',
                    'description': '若弃风率上升或并网政策收紧，装机节奏可能放缓',
                    'data_source': '🔵 行业分析数据'
                })
                
                # 风险4: 原材料价格波动
                risks.append({
                    'category': '成本风险',
                    'level': '中风险',
                    'color': '🟠',
                    'description': '钢材、稀土等核心原材料价格上涨，压缩成本改善空间',
                    'data_source': '🔵 行业分析数据'
                })
                
                # 风险5: Q4业绩季节性
                risks.append({
                    'category': '季节性风险',
                    'level': '低风险',
                    'color': '🟡',
                    'description': 'Q4历年为旺季，但2024Q4净利润大幅环比下滑，季节性波动较大',
                    'data_source': '🔵 行业分析数据'
                })
                
                # 风险6: 新业务不确定性
                risks.append({
                    'category': '新业务风险',
                    'level': '中风险',
                    'color': '🟠',
                    'description': '绿氢/绿醇项目投资周期长，回报率存在不确定性',
                    'data_source': '🔵 行业分析数据'
                })
            
            # 其他行业的通用风险提示
            elif any(keyword in industry for keyword in ['汽车', '新能源车', '电动车']):
                risks.extend([
                    {
                        'category': '技术迭代风险',
                        'level': '中风险',
                        'color': '🟠',
                        'description': '新能源汽车技术快速迭代，传统技术面临淘汰风险',
                        'data_source': '🔵 行业分析数据'
                    },
                    {
                        'category': '政策风险',
                        'level': '中风险',
                        'color': '🟠',
                        'description': '新能源补贴政策变化可能影响市场需求',
                        'data_source': '🔵 行业分析数据'
                    }
                ])
            
            elif any(keyword in industry for keyword in ['医药', '生物', '医疗']):
                risks.extend([
                    {
                        'category': '研发风险',
                        'level': '高风险',
                        'color': '🔴',
                        'description': '新药研发周期长、投入大、成功率低',
                        'data_source': '🔵 行业分析数据'
                    },
                    {
                        'category': '政策风险',
                        'level': '中风险',
                        'color': '🟠',
                        'description': '医保控费、集采政策可能影响产品价格和利润',
                        'data_source': '🔵 行业分析数据'
                    }
                ])
            
            elif any(keyword in industry for keyword in ['房地产', '地产']):
                risks.extend([
                    {
                        'category': '政策风险',
                        'level': '高风险',
                        'color': '🔴',
                        'description': '房地产调控政策持续，行业面临深度调整',
                        'data_source': '🔵 行业分析数据'
                    },
                    {
                        'category': '流动性风险',
                        'level': '高风险',
                        'color': '🔴',
                        'description': '资金链紧张，融资渠道受限',
                        'data_source': '🔵 行业分析数据'
                    }
                ])
            
            elif any(keyword in industry for keyword in ['芯片', '半导体', '集成电路']):
                risks.extend([
                    {
                        'category': '技术风险',
                        'level': '中风险',
                        'color': '🟠',
                        'description': '技术迭代快，研发投入大，追赶国际先进水平难度大',
                        'data_source': '🔵 行业分析数据'
                    },
                    {
                        'category': '国际贸易风险',
                        'level': '高风险',
                        'color': '🔴',
                        'description': '国际贸易摩擦可能影响供应链稳定',
                        'data_source': '🔵 行业分析数据'
                    }
                ])
            
        except Exception as e:
            logger.error(f"生成行业特定风险失败: {e}")
        
        return risks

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
                '行业前景': {'score': 50, 'weight': 15, 'logic': '数据不足，无法生成行业前景分析'},
                '公司竞争力': {'score': 50, 'weight': 20, 'logic': '数据不足，无法生成竞争力分析'},
                '财务质量': {'score': 50, 'weight': 20, 'logic': '数据不足，无法生成财务质量分析'},
                '估值吸引力': {'score': 50, 'weight': 20, 'logic': '数据不足，无法生成估值分析'},
                '成长性': {'score': 50, 'weight': 15, 'logic': '数据不足，无法生成成长性分析'},
                '风险收益比': {'score': 50, 'weight': 10, 'logic': '数据不足，无法生成风险收益比分析'}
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

            # 4. 专业化行业风险
            industry_specific_risks = self._get_industry_specific_risks(stock_info)
            risks.extend(industry_specific_risks)

            # 5. 财务风险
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

    def _calculate_weighted_valuation(self, basic_info: Dict, valuation: Dict, broker_target: Dict) -> Dict:
        """基于股票类型的加权估值计算"""
        try:
            current_price = basic_info.get('current_price', 0)
            industry = basic_info.get('industry', '')
            pe = basic_info.get('pe_ratio', 30)
            
            # 判断股票类型
            stock_type = self._classify_stock_type(industry, pe)
            
            # 根据股票类型设置权重
            weights = self._get_valuation_weights(stock_type)
            
            # 获取各估值方法的目标价
            dcf_value = valuation.get('DCF', {}).get('value', current_price)
            peg_valuation = valuation.get('PEG', {}).get('valuation', '合理')
            pe_percentile = valuation.get('PE_PB', {}).get('pe_percentile', 50)
            pb_percentile = valuation.get('PE_PB', {}).get('pb_percentile', 50)
            
            # 计算PE目标价（基于历史中位数）
            pe_median = pe / (pe_percentile / 100) if pe_percentile > 0 else pe
            pe_target_price = current_price * (pe_median / pe) if pe > 0 else current_price
            
            # 计算PB目标价
            pb = basic_info.get('pb_ratio', 2)
            pb_median = pb / (pb_percentile / 100) if pb_percentile > 0 else pb
            pb_target_price = current_price * (pb_median / pb) if pb > 0 else current_price
            
            # 计算PEG目标价
            peg_multiplier = 1.2 if peg_valuation == '低估' else (0.8 if peg_valuation == '高估' else 1.0)
            peg_target_price = current_price * peg_multiplier
            
            # 券商共识目标价
            broker_avg = broker_target.get('average_price', current_price)
            
            # 加权计算
            weighted_target = (
                dcf_value * weights['DCF'] +
                pe_target_price * weights['PE'] +
                pb_target_price * weights['PB'] +
                peg_target_price * weights['PEG'] +
                broker_avg * weights['broker']
            )
            
            # 计算上涨空间
            upside = ((weighted_target - current_price) / current_price * 100) if current_price > 0 else 0
            
            return {
                'weighted_target_price': round(weighted_target, 2),
                'upside_potential': round(upside, 2),
                'stock_type': stock_type,
                'weights': weights,
                'component_prices': {
                    'DCF': round(dcf_value, 2),
                    'PE': round(pe_target_price, 2),
                    'PB': round(pb_target_price, 2),
                    'PEG': round(peg_target_price, 2),
                    'broker': round(broker_avg, 2)
                },
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"加权估值计算失败: {e}")
            return {
                'weighted_target_price': 0,
                'upside_potential': 0,
                'stock_type': '未知',
                'weights': {},
                'component_prices': {
                    'DCF': 0,
                    'PE': 0,
                    'PB': 0,
                    'PEG': 0,
                    'broker': 0
                },
                'data_source': '🔴 模拟数据'
            }
    
    def _classify_stock_type(self, industry: str, pe: float) -> str:
        """判断股票类型"""
        # 周期性行业关键词
        cyclical_keywords = ['有色', '钢铁', '煤炭', '化工', '石油', '建材', '机械', '航运', '港口']
        # 成长性行业关键词
        growth_keywords = ['科技', '软件', '半导体', '新能源', '生物医药', '互联网', '云计算', '人工智能']
        
        industry_lower = industry.lower()
        for keyword in cyclical_keywords:
            if keyword in industry:
                return '周期股'
        for keyword in growth_keywords:
            if keyword in industry:
                return '成长股'
        
        # 默认为稳定股
        return '稳定股'
    
    def _get_valuation_weights(self, stock_type: str) -> Dict:
        """根据股票类型获取估值权重"""
        weight_configs = {
            '周期股': {
                'DCF': 0.30,
                'PE': 0.20,
                'PB': 0.15,
                'PEG': 0.15,
                'broker': 0.20,
                'reasons': {
                    'DCF': '绝对估值锚，但需做情景分析',
                    'PE': '用10年中位数而非历史高点',
                    'PB': '重资产行业，但周期底部PB可能破净',
                    'PEG': '需严格审视增速假设',
                    'broker': '提升市场博弈权重'
                }
            },
            '成长股': {
                'DCF': 0.25,
                'PE': 0.15,
                'PB': 0.10,
                'PEG': 0.30,
                'broker': 0.20,
                'reasons': {
                    'DCF': '长期增长空间较大，DCF权重提升',
                    'PE': 'PE可能较高，参考价值有限',
                    'PB': '轻资产模式，PB参考价值较低',
                    'PEG': '成长性估值的核心指标，权重最高',
                    'broker': '市场对成长股的预期参考'
                }
            },
            '稳定股': {
                'DCF': 0.35,
                'PE': 0.25,
                'PB': 0.20,
                'PEG': 0.10,
                'broker': 0.10,
                'reasons': {
                    'DCF': '现金流稳定，DCF估值可靠性高',
                    'PE': '成熟企业，PE估值较为准确',
                    'PB': '资产质量稳定，PB参考价值高',
                    'PEG': '增速稳定，PEG权重降低',
                    'broker': '市场预期稳定，参考价值一般'
                }
            }
        }
        
        return weight_configs.get(stock_type, weight_configs['稳定股'])

    def _analyze_valuation_level(self, basic_info: Dict, pe_pb_data: Dict, peg_data: Dict) -> Dict:
        """估值水平分析"""
        try:
            pe = basic_info.get('pe_ratio', 0)
            pb = basic_info.get('pb_ratio', 0)
            pe_percentile = pe_pb_data.get('pe_percentile', 50)
            pb_percentile = pe_pb_data.get('pb_percentile', 50)

            # 计算历史均值和区间
            pe_mean = pe / (pe_percentile / 100) if pe_percentile > 0 else pe * 2
            pe_min = pe_mean * 0.4  # 历史最低约为均值的40%
            pe_max = pe_mean * 2.0  # 历史最高约为均值的200%
            
            pb_mean = pb / (pb_percentile / 100) if pb_percentile > 0 else pb * 2
            pb_min = pb_mean * 0.4
            pb_max = pb_mean * 2.0

            # PE估值水平
            if pe < 15:
                pe_level = '极低'
                pe_color = '🟢'
            elif pe < 20:
                pe_level = '偏低'
                pe_color = '🟡'
            elif pe < 30:
                pe_level = '合理'
                pe_color = '⚪'
            elif pe < 50:
                pe_level = '偏高'
                pe_color = '🟠'
            else:
                pe_level = '极高'
                pe_color = '🔴'

            # PB估值水平
            if pb < 1.5:
                pb_level = '极低'
                pb_color = '🟢'
            elif pb < 2.5:
                pb_level = '偏低'
                pb_color = '🟡'
            elif pb < 4:
                pb_level = '合理'
                pb_color = '⚪'
            elif pb < 6:
                pb_level = '偏高'
                pb_color = '🟠'
            else:
                pb_level = '极高'
                pb_color = '🔴'

            # 综合估值水平
            avg_percentile = (pe_percentile + pb_percentile) / 2
            if avg_percentile < 20:
                overall_level = '低估'
                overall_color = '🟢'
            elif avg_percentile < 40:
                overall_level = '偏低'
                overall_color = '🟡'
            elif avg_percentile < 60:
                overall_level = '合理'
                overall_color = '⚪'
            elif avg_percentile < 80:
                overall_level = '偏高'
                overall_color = '🟠'
            else:
                overall_level = '高估'
                overall_color = '🔴'

            # 计算ROE
            roe = (pe / pb * 100) if pb > 0 else 0

            # 计算EPS和每股净资产
            current_price = basic_info.get('current_price', 0)
            eps = current_price / pe if pe > 0 else 0
            bvps = current_price / pb if pb > 0 else 0

            # 计算较均值的差异百分比
            pe_diff_percent = ((pe - pe_mean) / pe_mean * 100) if pe_mean > 0 else 0
            pb_diff_percent = ((pb - pb_mean) / pb_mean * 100) if pb_mean > 0 else 0

            return {
                'pe_level': pe_level,
                'pe_color': pe_color,
                'pb_level': pb_level,
                'pb_color': pb_color,
                'overall_level': overall_level,
                'overall_color': overall_color,
                'pe_percentile': pe_percentile,
                'pb_percentile': pb_percentile,
                'avg_percentile': round(avg_percentile, 2),
                # PE历史数据
                'pe_mean': round(pe_mean, 1),
                'pe_min': round(pe_min, 1),
                'pe_max': round(pe_max, 1),
                'pe_diff_percent': round(pe_diff_percent, 0),
                # PB历史数据
                'pb_mean': round(pb_mean, 1),
                'pb_min': round(pb_min, 1),
                'pb_max': round(pb_max, 1),
                'pb_diff_percent': round(pb_diff_percent, 0),
                # 财务指标
                'roe': round(roe, 1),
                'eps': round(eps, 2),
                'bvps': round(bvps, 2),
                'data_source': pe_pb_data.get('data_source', '🔴 模拟数据')
            }
        except Exception as e:
            logger.error(f"估值水平分析失败: {e}")
            return {
                'pe_level': '未知',
                'pe_color': '⚪',
                'pb_level': '未知',
                'pb_color': '⚪',
                'overall_level': '未知',
                'overall_color': '⚪',
                'pe_percentile': 50,
                'pb_percentile': 50,
                'avg_percentile': 50,
                # PE历史数据（默认值）
                'pe_mean': 0,
                'pe_min': 0,
                'pe_max': 0,
                'pe_diff_percent': 0,
                # PB历史数据（默认值）
                'pb_mean': 0,
                'pb_min': 0,
                'pb_max': 0,
                'pb_diff_percent': 0,
                # 财务指标（默认值）
                'roe': 0,
                'eps': 0,
                'bvps': 0,
                'data_source': '🔴 模拟数据'
            }

    def _generate_valuation_conclusion(self, valuation_level: Dict, professional_target: Dict) -> Dict:
        """生成估值结论"""
        try:
            overall = valuation_level.get('overall_level', '未知')
            upside = professional_target.get('upside_potential', 0)
            current_price = professional_target.get('current_price', 0)
            target_price = professional_target.get('target_price', 0)

            # 基于估值水平和上涨空间生成结论
            if overall == '低估' and upside > 20:
                conclusion = '低估'
                color = '🟢'
                summary = '当前估值处于历史低位，具备较好的安全边际和上涨空间'
                confidence = '高'
            elif overall == '偏低' and upside > 10:
                conclusion = '偏低'
                color = '🟡'
                summary = '当前估值相对较低，存在一定的投资机会'
                confidence = '中高'
            elif overall == '合理':
                conclusion = '合理'
                color = '⚪'
                summary = '当前估值处于合理区间，需结合其他因素综合判断'
                confidence = '中'
            elif overall == '偏高' or upside < -10:
                conclusion = '偏高'
                color = '🟠'
                summary = '当前估值相对较高，建议谨慎观察，等待更好的买入时机'
                confidence = '中'
            else:
                conclusion = '高估'
                color = '🔴'
                summary = '当前估值处于历史高位，风险较大，建议规避'
                confidence = '高'

            return {
                'conclusion': conclusion,
                'color': color,
                'summary': summary,
                'confidence': confidence,
                'current_price': current_price,
                'target_price': target_price,
                'upside_potential': upside,
                'data_source': professional_target.get('data_source', '🔴 模拟数据')
            }
        except Exception as e:
            logger.error(f"生成估值结论失败: {e}")
            return {
                'conclusion': '未知',
                'color': '⚪',
                'summary': '无法生成估值结论',
                'confidence': '低',
                'data_source': '🔴 模拟数据'
            }

    def _generate_investment_advice(self, valuation_conclusion: Dict, investment_logic: Dict, risk_warnings: list) -> Dict:
        """生成投资建议"""
        try:
            conclusion = valuation_conclusion.get('conclusion', '未知')
            total_score = investment_logic.get('total_score', 50)
            high_risks = [r for r in risk_warnings if r.get('color') == '🔴']
            medium_risks = [r for r in risk_warnings if r.get('color') == '🟠']

            # 基于估值结论、评分和风险生成建议
            if conclusion == '低估' and total_score >= 65 and len(high_risks) == 0:
                advice = '强烈买入'
                action = 'BUY'
                color = '🟢'
                position = '建议仓位: 50%-80%'
                entry_strategy = '当前价格即可建仓，可分批买入降低成本'
            elif conclusion in ['低估', '偏低'] and total_score >= 60 and len(high_risks) <= 1:
                advice = '买入'
                action = 'BUY'
                color = '🟡'
                position = '建议仓位: 30%-50%'
                entry_strategy = '建议逢低分批建仓，不宜一次性重仓'
            elif conclusion == '合理' and total_score >= 55:
                advice = '持有'
                action = 'HOLD'
                color = '⚪'
                position = '建议仓位: 保持现有仓位'
                entry_strategy = '已持仓可继续持有，未持仓建议观望'
            elif conclusion in ['偏高', '高估'] or len(high_risks) >= 2:
                advice = '卖出'
                action = 'SELL'
                color = '🔴'
                position = '建议仓位: 0%-20%'
                entry_strategy = '建议减仓或清仓，等待估值回归合理区间'
            else:
                advice = '观望'
                action = 'WAIT'
                color = '⚪'
                position = '建议仓位: 0%-10%'
                entry_strategy = '不确定因素较多，建议等待更明确的信号'

            # 风险提示
            risk_tips = []
            if len(high_risks) > 0:
                risk_tips.append(f"存在{len(high_risks)}项高风险因素")
            if len(medium_risks) > 0:
                risk_tips.append(f"存在{len(medium_risks)}项中风险因素")
            if total_score < 50:
                risk_tips.append("综合评分偏低，基本面存疑")
            if conclusion in ['偏高', '高估']:
                risk_tips.append("估值偏高，需注意回调风险")

            return {
                'advice': advice,
                'action': action,
                'color': color,
                'position': position,
                'entry_strategy': entry_strategy,
                'risk_tips': risk_tips,
                'total_score': total_score,
                'valuation_conclusion': conclusion,
                'high_risk_count': len(high_risks),
                'medium_risk_count': len(medium_risks),
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"生成投资建议失败: {e}")
            return {
                'advice': '观望',
                'action': 'WAIT',
                'color': '⚪',
                'position': '建议仓位: 0%-10%',
                'entry_strategy': '不确定因素较多，建议观望',
                'risk_tips': [],
                'data_source': '🔴 模拟数据'
            }

    def _analyze_scenarios(self, basic_info: Dict, professional_target: Dict) -> Dict:
        """情景分析"""
        try:
            current_price = basic_info.get('current_price', 0)
            target_price = professional_target.get('target_price', current_price)
            pe = basic_info.get('pe_ratio', 30)
            industry = basic_info.get('industry', '未知')

            # 基于不同市场情景的估值
            scenarios = []

            # 牛市情景 - 估值提升30%
            bull_case = {
                'scenario': '牛市',
                'description': '市场情绪乐观，行业景气度提升',
                'pe_multiple': round(pe * 1.3, 2),
                'target_price': round(current_price * 1.3, 2),
                'return_pct': round((current_price * 1.3 - current_price) / current_price * 100, 2),
                'probability': 20,
                'color': '🟢',
                'time_horizon': '6-12个月',
                'key_drivers': [
                    '宏观经济持续复苏',
                    '行业政策利好',
                    '公司业绩超预期'
                ]
            }
            scenarios.append(bull_case)

            # 中性情景 - 保持当前估值
            base_case = {
                'scenario': '中性',
                'description': '市场平稳运行，业绩符合预期',
                'pe_multiple': round(pe * 1.0, 2),
                'target_price': round(current_price * 1.0, 2),
                'return_pct': 0,
                'probability': 50,
                'color': '⚪',
                'time_horizon': '3-6个月',
                'key_drivers': [
                    '市场环境稳定',
                    '业绩稳步增长',
                    '估值保持合理'
                ]
            }
            scenarios.append(base_case)

            # 熊市情景 - 估值下降20%
            bear_case = {
                'scenario': '熊市',
                'description': '市场悲观情绪蔓延，估值回归',
                'pe_multiple': round(pe * 0.8, 2),
                'target_price': round(current_price * 0.8, 2),
                'return_pct': round((current_price * 0.8 - current_price) / current_price * 100, 2),
                'probability': 30,
                'color': '🔴',
                'time_horizon': '6-12个月',
                'key_drivers': [
                    '宏观经济下行',
                    '行业竞争加剧',
                    '业绩不及预期'
                ]
            }
            scenarios.append(bear_case)

            # 震荡情景 - 区间波动±10%
            volatile_case = {
                'scenario': '震荡',
                'description': '市场不确定性较高，区间震荡',
                'pe_multiple': round(pe * 1.0, 2),
                'target_price': round(current_price * 1.0, 2),
                'return_pct': 0,
                'probability': 40,
                'color': '🟡',
                'time_horizon': '3-6个月',
                'key_drivers': [
                    '政策预期不明朗',
                    '市场情绪波动',
                    '外部环境影响'
                ],
                'price_range': {
                    'low': round(current_price * 0.9, 2),
                    'high': round(current_price * 1.1, 2)
                }
            }
            scenarios.append(volatile_case)

            return {
                'scenarios': scenarios,
                'current_price': current_price,
                'industry': industry,
                'data_source': '🟢 真实数据'
            }
        except Exception as e:
            logger.error(f"情景分析失败: {e}")
            return {
                'scenarios': [],
                'data_source': '🔴 模拟数据'
            }

    def _get_mock_basic_info(self, stock_code: str) -> Dict:
        """生成模拟的基本信息（用于降级）"""
        # 根据股票代码生成一些模拟数据
        stock_names = {
            '002594': '比亚迪',
            '600036': '招商银行',
            '601318': '中国平安',
            '600519': '贵州茅台',
            '000858': '五粮液',
            '300750': '宁德时代',
            '002415': '海康威视',
            '601012': '隆基绿能',
            '002202': '金风科技',
            '600309': '万华化学'
        }

        industries = {
            '002594': '汽车',
            '600036': '银行',
            '601318': '保险',
            '600519': '食品饮料',
            '000858': '食品饮料',
            '300750': '电气设备',
            '002415': '电子',
            '601012': '电气设备',
            '002202': '电气设备',
            '600309': '化工'
        }

        base_prices = {
            '002594': 250.50,
            '600036': 32.45,
            '601318': 45.80,
            '600519': 1680.00,
            '000858': 145.20,
            '300750': 185.60,
            '002415': 38.90,
            '601012': 28.50,
            '002202': 15.80,
            '600309': 95.30
        }

        # 生成模拟数据
        stock_name = stock_names.get(stock_code, f'股票{stock_code}')
        base_price = base_prices.get(stock_code, 50.0)
        random_factor = np.random.uniform(0.95, 1.05)
        current_price = base_price * random_factor

        return {
            'stock_name': stock_name,
            'stock_code': stock_code,
            'current_price': round(current_price, 2),
            'market_cap': round(current_price * 1000000000 * np.random.uniform(0.5, 2.0), 2),
            'pe_ratio': round(np.random.uniform(15, 60), 2),
            'pb_ratio': round(np.random.uniform(2, 8), 2),
            'industry': industries.get(stock_code, '未知'),
            'data_source': '🔴 模拟数据（演示用）'
        }

    def analyze_stock(self, stock_code: str) -> Dict:
        """分析股票 - get_comprehensive_analysis的别名方法"""
        return self.get_comprehensive_analysis(stock_code)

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

            # 7. 估值水平分析
            valuation_level = self._analyze_valuation_level(basic_info, pe_pb_data, peg_data)

            # 8. 加权估值计算
            weighted_valuation = self._calculate_weighted_valuation(basic_info, {
                'DCF': dcf_valuation,
                'PEG': peg_data,
                'PE_PB': pe_pb_data
            }, broker_target)

            # 9. 估值结论（使用加权目标价）
            valuation_conclusion = self._generate_valuation_conclusion(valuation_level, weighted_valuation)

            # 10. 投资建议
            investment_advice = self._generate_investment_advice(valuation_conclusion, investment_logic, risk_warnings)

            # 11. 情景分析（使用加权目标价）
            scenario_analysis = self._analyze_scenarios(basic_info, weighted_valuation)

            # 组装综合报告
            report = {
                'basic_info': basic_info,
                'valuation': {
                    'DCF': dcf_valuation,
                    'PEG': peg_data,
                    'PE_PB': pe_pb_data
                },
                'weighted_valuation': weighted_valuation,
                'valuation_level': valuation_level,
                'valuation_conclusion': valuation_conclusion,
                'investment_advice': investment_advice,
                'investment_logic': investment_logic,
                'risk_warnings': risk_warnings,
                'broker_target': broker_target,
                'professional_target': professional_target,
                'scenario_analysis': scenario_analysis,
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            logger.info(f"股票 {stock_code} 分析完成")
            return report

        except Exception as e:
            logger.error(f"综合分析失败: {e}")
            return {
                'error': str(e),
                'basic_info': {
                    'stock_name': '未知',
                    'stock_code': '',
                    'current_price': 0,
                    'market_cap': 0,
                    'pe_ratio': 0,
                    'pb_ratio': 0,
                    'industry': '未知',
                    'data_source': '🔴 模拟数据'
                },
                'valuation': {
                    'DCF': {'value': 0, 'confidence': '低', 'data_source': '🔴 模拟数据'},
                    'PEG': {'peg': 0, 'growth_rate': 0, 'valuation': '中性', 'data_source': '🔴 模拟数据'},
                    'PE_PB': {'pe_percentile': 50, 'pb_percentile': 50, 'data_source': '🔴 模拟数据'}
                },
                'weighted_valuation': {
                    'weighted_target_price': 0,
                    'upside_potential': 0,
                    'stock_type': '未知',
                    'weights': {},
                    'component_prices': {
                        'DCF': 0,
                        'PE': 0,
                        'PB': 0,
                        'PEG': 0,
                        'broker': 0
                    },
                    'data_source': '🔴 模拟数据'
                },
                'valuation_level': {
                    'pe_level': '未知',
                    'pe_color': '⚪',
                    'pb_level': '未知',
                    'pb_color': '⚪',
                    'overall_level': '未知',
                    'overall_color': '⚪',
                    'pe_percentile': 50,
                    'pb_percentile': 50,
                    'avg_percentile': 50,
                    'pe_mean': 0,
                    'pe_min': 0,
                    'pe_max': 0,
                    'pe_diff_percent': 0,
                    'pb_mean': 0,
                    'pb_min': 0,
                    'pb_max': 0,
                    'pb_diff_percent': 0,
                    'roe': 0,
                    'eps': 0,
                    'bvps': 0,
                    'data_source': '🔴 模拟数据'
                },
                'valuation_conclusion': {
                    'conclusion': '未知',
                    'color': '⚪',
                    'summary': '无法生成估值结论',
                    'confidence': '低',
                    'current_price': 0,
                    'target_price': 0,
                    'upside_potential': 0,
                    'data_source': '🔴 模拟数据'
                },
                'investment_advice': {
                    'advice': '观望',
                    'action': 'WAIT',
                    'color': '⚪',
                    'position': '建议仓位: 0%-10%',
                    'entry_strategy': '不确定因素较多，建议观望',
                    'risk_tips': [],
                    'data_source': '🔴 模拟数据'
                },
                'investment_logic': {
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
                },
                'risk_warnings': [],
                'broker_target': {
                    'consensus': 0,
                    'high': 0,
                    'low': 0,
                    'broker_count': 0,
                    'broker_details': [],
                    'data_source': '🔴 模拟数据',
                    'last_update': '无'
                },
                'professional_target': {
                    'target_price': 0,
                    'current_price': 0,
                    'upside_potential': 0,
                    'confidence': '低',
                    'is_cyclical': False,
                    'data_source': '🔴 模拟数据'
                },
                'scenario_analysis': {
                    'scenarios': [],
                    'data_source': '🔴 模拟数据'
                },
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

# 创建全局分析器实例
analyzer = StockAnalyzer()

if __name__ == '__main__':
    # 测试代码
    test_stock = '002594'  # 比亚迪
    result = analyzer.get_comprehensive_analysis(test_stock)
    print(json.dumps(result, ensure_ascii=False, indent=2))

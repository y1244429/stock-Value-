# 股票分析数据源说明

## 当前状态

由于网络环境限制，AKShare的实时数据API无法正常访问。系统已自动切换到**模拟数据模式**。

## 数据源标识

- **🟢 真实数据**: 从真实数据源获取的股票信息
- **🔴 模拟数据**: 用于演示的模拟数据（当前模式）

## 如何获取真实数据

### 方案1：修改配置文件

编辑 `config.py` 文件，将 `STOCK_USE_REAL_DATA` 设置为 `True`：

```python
# 数据源配置
STOCK_USE_REAL_DATA = True  # 设置为 True 尝试使用真实数据
```

然后重启应用。

### 方案2：使用TuShare Pro（推荐）

TuShare Pro提供更稳定的数据访问服务：

1. 注册TuShare账号：https://tushare.pro/register
2. 获取API Token
3. 安装TuShare Pro：`pip install tushare`
4. 在 `config.py` 中配置：

```python
TUSHARE_TOKEN = "你的token"  # 填入你的TuShare token
STOCK_USE_REAL_DATA = True
```

### 方案3：检查网络环境

当前AKShare的以下API无法访问：
- `stock_individual_info_em` - 东方财富个股信息
- `stock_zh_a_spot_em` - 东方财富实时行情
- `stock_board_industry_cons_em` - 行业数据

可能的原因：
1. 公司/学校网络防火墙限制
2. 需要代理访问
3. 东方财富服务器在特定地区访问不稳定

**解决方法：**
- 尝试使用移动网络或其他网络环境
- 配置代理服务器
- 使用TuShare Pro等更稳定的数据源

### 方案4：使用其他数据源

系统支持集成其他数据源，包括：

1. **新浪财经API**
   - 免费，无需注册
   - 访问相对稳定
   - 但数据精度较低

2. **腾讯财经API**
   - 免费，无需注册
   - 访问稳定
   - 数据较为准确

3. **Wind金融终端**
   - 专业级数据源
   - 需要付费订阅
   - 数据最全面准确

## 当前模拟数据说明

当前模拟数据基于以下原则生成：

1. **股价**: 基于历史价格范围随机生成
2. **市盈率**: 15-60倍之间随机
3. **市净率**: 2-8倍之间随机
4. **市值**: 基于股价和流通股数计算
5. **行业**: 根据股票代码预设

## 功能完整性

即使使用模拟数据，系统的以下功能仍然完全可用：

✅ 6维投资逻辑框架
✅ 颜色编码风险警告系统
✅ DCF、PEG、PE/PB估值模型
✅ 券商目标价汇总
✅ 专业目标价计算
✅ 周期股适配权重
✅ 前端展示界面

唯一不同的是，数据值是模拟生成的，而非真实市场数据。

## 技术细节

### AKShare连接失败的原因

错误日志显示：
```
('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'))
```

这表明：
1. 网络连接被服务器端主动关闭
2. 可能是由于：
   - 频繁访问被限制
   - IP被临时封禁
   - 网络防火墙拦截
   - 服务器负载过高

### 系统降级策略

系统实现了智能降级：
1. 首先尝试AKShare方法1
2. 失败后尝试AKShare方法2
3. 仍然失败则切换到模拟数据
4. 记录详细的错误日志

## 建议

1. **短期**: 使用模拟数据进行功能演示和测试
2. **中期**: 配置TuShare Pro获取稳定数据
3. **长期**: 根据需求选择付费的专业数据源

## 联系与支持

如需帮助配置真实数据源，请参考：
- TuShare官方文档：https://tushare.pro/document/2
- AKShare官方文档：https://akshare.akfamily.xyz/

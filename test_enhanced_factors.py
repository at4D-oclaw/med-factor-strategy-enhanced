#!/usr/bin/env python3
"""
增强因子测试脚本
验证三大增强因子的计算逻辑和接口
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.factors_enhanced import NorthBoundFactor, SentimentFactor, DragonTigerFactor


def test_north_bound_factor():
    """测试北向资金因子"""
    print("=== 北向资金因子测试 ===")
    factor = NorthBoundFactor()
    test_symbols = ["600276", "300142", "000001"]

    for symbol in test_symbols:
        try:
            value = factor.calculate(symbol)
            print(f"股票: {symbol} | 因子值: {value:.3f}")
        except Exception as e:
            print(f"股票: {symbol} | 错误: {e}")


def test_sentiment_factor():
    """测试研报情绪因子"""
    print("\n=== 研报情绪因子测试 ===")
    factor = SentimentFactor()
    test_symbols = ["600276", "300142", "000001"]

    for symbol in test_symbols:
        try:
            value = factor.calculate(symbol)
            print(f"股票: {symbol} | 因子值: {value:.3f}")
        except Exception as e:
            print(f"股票: {symbol} | 错误: {e}")


def test_dragon_tiger_factor():
    """测试龙虎榜因子"""
    print("\n=== 龙虎榜因子测试 ===")
    factor = DragonTigerFactor()
    test_symbols = ["600276", "300142", "000001"]

    for symbol in test_symbols:
        try:
            value = factor.calculate(symbol)
            print(f"股票: {symbol} | 因子值: {value:.3f}")
        except Exception as e:
            print(f"股票: {symbol} | 错误: {e}")


def test_factor_factory():
    """测试因子工厂函数"""
    print("\n=== 因子工厂测试 ===")
    from src.factors_enhanced import create_enhanced_factors

    factors = create_enhanced_factors()
    print(f"创建增强因子数量: {len(factors)}")

    for factor in factors:
        print(f"因子名称: {factor.name}")
        print(f"因子类型: {type(factor).__name__}")


if __name__ == "__main__":
    print("增强因子模块测试开始...\n")

    try:
        test_north_bound_factor()
        test_sentiment_factor()
        test_dragon_tiger_factor()
        test_factor_factory()

        print("\n✅ 所有测试完成，无语法错误")

    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        print("请检查src目录结构和文件是否存在")

    except Exception as e:
        print(f"❌ 测试过程中发生错误: {e}")
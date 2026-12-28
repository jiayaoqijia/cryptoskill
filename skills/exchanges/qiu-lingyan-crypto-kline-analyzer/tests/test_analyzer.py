import importlib.util
import io
import json
import math
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCRIPTS)

import backtest  # noqa: E402
import kline_analyzer as ka  # noqa: E402
import multi_timeframe as mt  # noqa: E402


def make_rows(n=260):
    """Deterministic synthetic hourly candles with an uptrend and an oscillation."""
    rows = []
    base_time = 1700000000000
    prev_close = 100.0
    for i in range(n):
        close = 100 + i * 0.12 + 6 * math.sin(i / 9.0) + 2 * math.sin(i / 3.0)
        o = prev_close
        c = close
        h = max(o, c) + 0.4 + 0.1 * abs(math.sin(i))
        l = min(o, c) - 0.4 - 0.1 * abs(math.cos(i))
        v = 1000 + 400 * math.sin(i / 4.0) + i
        rows.append({
            "open_time": base_time + i * 3600000,
            "open": o, "high": h, "low": l, "close": c,
            "volume": max(v, 10.0),
            "close_time": base_time + i * 3600000 + 3599999,
            "quote_volume": c * v, "trades": int(v),
        })
        prev_close = close
    return rows


class TestIndicators(unittest.TestCase):
    def test_indicator_values(self):
        rows = ka.add_indicators(make_rows())
        last = rows[-1]
        closes = [r["close"] for r in rows]
        self.assertAlmostEqual(last["ma20"], sum(closes[-20:]) / 20)
        self.assertAlmostEqual(last["boll_mid"], sum(closes[-20:]) / 20)
        self.assertLess(last["boll_low"], last["boll_mid"])
        self.assertLess(last["boll_mid"], last["boll_up"])
        self.assertTrue(0 <= last["rsi14"] <= 100)
        self.assertIsNotNone(last["ma60"])
        self.assertLess(last["ma60"], last["ma20"])  # synthetic uptrend

    def test_indicators_are_causal(self):
        a = ka.add_indicators(make_rows())
        b_rows = make_rows()
        b_rows[-1]["close"] *= 2
        b = ka.add_indicators(b_rows)
        for key in ("ma5", "ma20", "rsi14", "dif", "dea", "macd", "boll_up"):
            self.assertEqual(a[100][key], b[100][key], key)

    def test_rsi_reference_wilder(self):
        closes = [44.0] * 14 + [44, 44.5, 45, 45.5, 46, 46.5, 47]
        rsis = ka._rsi_series(closes, 14)
        self.assertIsNone(rsis[10])
        self.assertTrue(all(v is None or 0 <= v <= 100 for v in rsis))
        self.assertIsNotNone(rsis[-1])

    def test_futures_context_parsing(self):
        seen = {}

        def fake(hosts, path, params):
            seen[path] = params
            if "premiumIndex" in path:
                return {"markPrice": "50000.5", "indexPrice": "49990.0",
                        "lastFundingRate": "0.0001", "nextFundingTime": 1700003600000}
            if "openInterestHist" in path:
                return [{"sumOpenInterest": str(1000 + i * 10)} for i in range(25)]
            raise AssertionError(path)

        with mock.patch.object(ka, "_request_json", side_effect=fake):
            fx = ka.fetch_futures_context("BTCUSDT")
        self.assertAlmostEqual(fx["mark_price"], 50000.5)
        self.assertAlmostEqual(fx["funding_rate"], 0.0001)
        self.assertAlmostEqual(fx["open_interest"], 1240.0)
        self.assertAlmostEqual(fx["open_interest_change_24h_pct"], 24.0)
        self.assertIn("next_funding_time", fx)
        self.assertEqual(seen["/futures/data/openInterestHist"]["limit"], 25)

    def test_futures_context_omits_funding_when_premium_fails(self):
        def fake(hosts, path, params):
            if "premiumIndex" in path:
                raise RuntimeError("HTTP 451")
            if "openInterestHist" in path:
                return [{"sumOpenInterest": "1000"}, {"sumOpenInterest": "1100"}]
            raise AssertionError(path)

        with mock.patch.object(ka, "_request_json", side_effect=fake):
            fx = ka.fetch_futures_context("BTCUSDT")
        self.assertNotIn("funding_rate", fx)
        self.assertAlmostEqual(fx["open_interest"], 1100.0)


class TestPatternsAndSignals(unittest.TestCase):
    def test_doji_detected(self):
        rows = [
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5},
            {"open": 100.5, "high": 101.5, "low": 99.5, "close": 100.0},
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
        ]
        names = [p[0] for p in ka.detect_patterns(rows)]
        self.assertIn("Doji", names)

    def test_analysis_shape_and_probabilities(self):
        rows = ka.add_indicators(make_rows())
        a = ka.build_analysis(rows, "btcusdt", "1h", realtime=None, futures=None)
        self.assertEqual(a["symbol"], "BTCUSDT")
        self.assertTrue(-5 <= a["score"] <= 5)
        p = a["prediction"]
        self.assertEqual(p["prob_up"] + p["prob_down"] + p["prob_flat"], 100)
        self.assertTrue(all(0 <= p[k] <= 100 for k in ("prob_up", "prob_down", "prob_flat")))
        self.assertIn(p["bias"], ("bullish", "bearish", "neutral"))
        self.assertTrue(a["signals"])
        json.dumps(a)  # must be JSON-serialisable

    def test_equal_price_signals_are_neutral(self):
        rows = make_rows(100)
        for r in rows:
            r["open"] = r["high"] = r["low"] = r["close"] = 100.0
        rows = ka.add_indicators(rows)
        signals = {s["name"]: s["direction"] for s in ka.compute_signals(rows)}
        self.assertEqual(signals["Price vs MA20"], 0)
        self.assertEqual(signals["MACD"], 0)
        self.assertEqual(signals["Bollinger Bands"], 0)
        a = ka.build_analysis(rows, "BTCUSDT", "1h")
        self.assertEqual(a["score"], 0)

    def test_short_history_report_handles_missing_ma60(self):
        rows = ka.add_indicators(make_rows(30))
        a = ka.build_analysis(rows, "BTCUSDT", "1h")
        for lang in ("en", "zh"):
            buf = io.StringIO()
            with redirect_stdout(buf):
                ka.print_report(a, lang)
            self.assertIn("MA60: N/A", buf.getvalue())

    def test_report_omits_missing_funding_and_hardcoded_quote_unit(self):
        rows = ka.add_indicators(make_rows())
        a = ka.build_analysis(
            rows, "ETHBTC", "1h",
            realtime={"price": 0.05, "change_pct": 1.2, "high": 0.051,
                      "low": 0.049, "volume": 100.0, "quote_volume": 12340.0},
            futures={"mark_price": 0.05, "open_interest": 1000.0},
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            ka.print_report(a, "en")
        out = buf.getvalue()
        self.assertNotIn("Funding rate", out)
        self.assertNotIn("+0.0000%", out)
        self.assertNotIn("USDT", out)

    def test_json_mode_keeps_stdout_parseable_when_plotting(self):
        rows = make_rows(80)
        argv = ["kline_analyzer.py", "--json", "--limit", "80"]
        buf, err = io.StringIO(), io.StringIO()
        with mock.patch.object(ka, "fetch_klines", return_value=[dict(r) for r in rows]), \
                mock.patch.object(ka, "plot_chart", return_value=True), \
                mock.patch.object(sys, "argv", argv), \
                redirect_stdout(buf), redirect_stderr(err):
            ka.main()
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["symbol"], "BTCUSDT")
        self.assertNotIn("Chart saved:", buf.getvalue())
        self.assertIn("Chart saved:", err.getvalue())

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib not installed")
    def test_plot_replaces_symlink_instead_of_following_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            victim = os.path.join(tmp, "victim.txt")
            with open(victim, "w", encoding="utf-8") as f:
                f.write("keep")
            link = os.path.join(tmp, "chart.png")
            os.symlink(victim, link)
            rows = ka.add_indicators(make_rows(30))
            self.assertTrue(ka.plot_chart(rows, "BTCUSDT", "1h", link))
            with open(victim, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), "keep")
            self.assertFalse(os.path.islink(link))
            with open(link, "rb") as f:
                self.assertTrue(f.read(8).startswith(b"\x89PNG"))

    def test_text_reports_both_languages(self):
        rows = ka.add_indicators(make_rows())
        a = ka.build_analysis(rows, "BTCUSDT", "1h",
                              realtime={"price": 123.4, "change_pct": 1.2, "high": 125.0,
                                        "low": 120.0, "volume": 100.0, "quote_volume": 12340.0},
                              futures={"mark_price": 123.5, "funding_rate": 0.0001,
                                       "open_interest": 1000.0, "open_interest_change_24h_pct": 1.5})
        buf = io.StringIO()
        with redirect_stdout(buf):
            ka.print_report(a, "en")
        out_en = buf.getvalue()
        self.assertIn("Technical Analysis", out_en)
        self.assertIn("Disclaimer", out_en)
        buf = io.StringIO()
        with redirect_stdout(buf):
            ka.print_report(a, "zh")
        out_zh = buf.getvalue()
        self.assertIn("免责声明", out_zh)
        self.assertIn("技术分析报告", out_zh)


class TestBacktest(unittest.TestCase):
    def test_backtest_metrics(self):
        res = backtest.run_backtest(make_rows(), fee_bps=10, enter=2, exit_at=-1)
        for k in ("strategy_return_pct", "buy_hold_return_pct", "max_drawdown_pct",
                  "trades", "win_rate_pct", "avg_trade_pct", "exposure_pct"):
            self.assertIn(k, res)
            self.assertIsInstance(res[k], (int, float))
        self.assertLessEqual(res["max_drawdown_pct"], 0)
        self.assertGreaterEqual(res["trades"], 0)
        self.assertTrue(0 <= res["win_rate_pct"] <= 100)

    def test_backtest_rejects_short_history(self):
        with self.assertRaises(ValueError):
            backtest.run_backtest(make_rows(50))

    def test_backtest_deducts_final_exit_fee(self):
        rows = make_rows(100)
        for r in rows:
            r["open"] = r["high"] = r["low"] = r["close"] = 100.0
        with mock.patch.object(backtest, "compute_signals", return_value=[{"direction": 5}]):
            res = backtest.run_backtest(rows, fee_bps=10, enter=2, exit_at=-1)
        self.assertEqual(res["trades"], 1)
        self.assertEqual(res["strategy_return_pct"], -0.2)
        self.assertEqual(res["avg_trade_pct"], -0.2)


class TestMultiTimeframe(unittest.TestCase):
    def test_vs_ma20_labels(self):
        self.assertEqual(mt.format_vs_ma20(100, None), "N/A")
        self.assertEqual(mt.format_vs_ma20(101, 100), "above")
        self.assertEqual(mt.format_vs_ma20(99, 100), "below")
        self.assertEqual(mt.format_vs_ma20(100, 100), "at")
        self.assertEqual(mt.format_vs_ma20(101, 100, zh=True), "上方")
        self.assertEqual(mt.format_vs_ma20(99, 100, zh=True), "下方")
        self.assertEqual(mt.format_vs_ma20(100, 100, zh=True), "持平")

    def test_chinese_header_names_ma20_comparison(self):
        rows = ka.add_indicators(make_rows())
        analysis = ka.build_analysis(rows, "BTCUSDT", "1h")
        argv = ["multi_timeframe.py", "--timeframes", "1h", "--lang", "zh"]
        buf = io.StringIO()
        with mock.patch.object(mt, "analyze_stock", return_value=analysis), \
                mock.patch.object(sys, "argv", argv), redirect_stdout(buf):
            mt.main()
        out = buf.getvalue()
        self.assertIn("相对MA20", out)
        self.assertNotIn("MACD", out)


if __name__ == "__main__":
    unittest.main()

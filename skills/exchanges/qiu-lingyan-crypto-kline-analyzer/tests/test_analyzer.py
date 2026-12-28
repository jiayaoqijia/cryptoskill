import importlib.util
import io
import json
import math
import os
import sys
import tempfile
import time
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCRIPTS)

import backtest  # noqa: E402
import batch_analyze as ba  # noqa: E402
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
        window = closes[-20:]
        population_sd = math.sqrt(sum((x - last["boll_mid"]) ** 2 for x in window) / 20)
        self.assertAlmostEqual(last["boll_up"], last["boll_mid"] + 2 * population_sd)
        self.assertAlmostEqual(last["boll_low"], last["boll_mid"] - 2 * population_sd)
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
        closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42,
                  45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28]
        rsis = ka._rsi_series(closes, 14)
        self.assertIsNone(rsis[10])
        self.assertAlmostEqual(rsis[14], 70.464135, places=5)
        flat = ka._rsi_series([44.0] * 20, 14)
        self.assertTrue(all(v is None for v in flat))

    def test_futures_context_parsing(self):
        seen = {}

        def fake(hosts, path, params):
            seen[path] = params
            if "premiumIndex" in path:
                return {"markPrice": "50000.5", "indexPrice": "49990.0",
                        "lastFundingRate": "0.0001", "nextFundingTime": 1700003600000}
            if "openInterestHist" in path:
                return [{"sumOpenInterest": str(1000 + i * 10),
                         "timestamp": 1700000000000 + i * 3600 * 1000} for i in range(25)]
            raise AssertionError(path)

        with mock.patch.object(ka, "_request_json", side_effect=fake):
            fx = ka.fetch_futures_context("BTCUSDT")
        self.assertAlmostEqual(fx["mark_price"], 50000.5)
        self.assertAlmostEqual(fx["funding_rate"], 0.0001)
        self.assertAlmostEqual(fx["open_interest"], 1240.0)
        self.assertAlmostEqual(fx["open_interest_change_24h_pct"], 24.0)
        self.assertIn("next_funding_time", fx)
        self.assertEqual(seen["/futures/data/openInterestHist"]["limit"], 25)

    def test_futures_context_requires_24h_span_for_oi_change(self):
        def fake(hosts, path, params):
            if "premiumIndex" in path:
                return {"markPrice": "50000.5"}
            if "openInterestHist" in path:
                return [{"sumOpenInterest": str(1000 + i * 10),
                         "timestamp": 1700000000000 + i * 3600 * 1000} for i in range(6)]
            raise AssertionError(path)

        with mock.patch.object(ka, "_request_json", side_effect=fake):
            fx = ka.fetch_futures_context("NEWUSDT")
        self.assertAlmostEqual(fx["open_interest"], 1050.0)
        self.assertNotIn("open_interest_change_24h_pct", fx)

    def test_futures_context_requires_timestamps_for_oi_change(self):
        def fake(hosts, path, params):
            if "premiumIndex" in path:
                return {"markPrice": "50000.5"}
            if "openInterestHist" in path:
                return [{"sumOpenInterest": "1000"}, {"sumOpenInterest": "1100"}]
            raise AssertionError(path)

        with mock.patch.object(ka, "_request_json", side_effect=fake):
            fx = ka.fetch_futures_context("BTCUSDT")
        self.assertAlmostEqual(fx["open_interest"], 1100.0)
        self.assertNotIn("open_interest_change_24h_pct", fx)

    def test_futures_context_omits_funding_when_premium_fails(self):
        def fake(hosts, path, params):
            if "premiumIndex" in path:
                raise RuntimeError("HTTP 451")
            if "openInterestHist" in path:
                return [{"sumOpenInterest": "1000"}, {"sumOpenInterest": "1100"}]
            raise AssertionError(path)

        err = io.StringIO()
        with mock.patch.object(ka, "_request_json", side_effect=fake), redirect_stderr(err):
            fx = ka.fetch_futures_context("BTCUSDT")
        self.assertNotIn("funding_rate", fx)
        self.assertAlmostEqual(fx["open_interest"], 1100.0)
        self.assertIn("premiumIndex unavailable", err.getvalue())


class TestPatternsAndSignals(unittest.TestCase):
    def test_doji_detected(self):
        rows = [
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5},
            {"open": 100.5, "high": 101.5, "low": 99.5, "close": 100.0},
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
        ]
        names = [p[0] for p in ka.detect_patterns(rows)]
        self.assertIn("Doji", names)

    def test_shadow_patterns_direction(self):
        hanging = [
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
            {"open": 100.0, "high": 110.0, "low": 100.0, "close": 110.0},
            {"open": 110.5, "high": 111.2, "low": 107.0, "close": 111.0},
        ]
        pats = ka.detect_patterns(hanging)
        self.assertIn(("Hanging man", "上吊线", -1), pats)
        self.assertNotIn("Hammer", [p[0] for p in pats])
        hammer = [
            {"open": 110.0, "high": 110.0, "low": 109.0, "close": 110.0},
            {"open": 110.0, "high": 110.0, "low": 100.0, "close": 100.0},
            {"open": 99.5, "high": 100.2, "low": 96.0, "close": 100.0},
        ]
        pats = ka.detect_patterns(hammer)
        self.assertIn(("Hammer", "锤子线", 1), pats)
        shooting = [
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
            {"open": 100.0, "high": 110.0, "low": 100.0, "close": 110.0},
            {"open": 110.0, "high": 113.0, "low": 109.4, "close": 109.5},
        ]
        pats = ka.detect_patterns(shooting)
        self.assertIn(("Shooting star", "流星线", -1), pats)
        self.assertNotIn("Hanging man", [p[0] for p in pats])

    def test_upper_shadow_after_decline_is_inverted_hammer(self):
        rows = [
            {"open": 110.0, "high": 110.0, "low": 109.0, "close": 110.0},
            {"open": 110.0, "high": 110.0, "low": 100.0, "close": 100.0},
            {"open": 100.0, "high": 103.5, "low": 99.8, "close": 101.0},
        ]
        pats = ka.detect_patterns(rows)
        self.assertIn(("Inverted hammer", "倒锤子线", 1), pats)
        self.assertNotIn("Shooting star", [p[0] for p in pats])
        flat = [
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
            {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
            {"open": 100.0, "high": 103.5, "low": 99.8, "close": 101.0},
        ]
        pats = ka.detect_patterns(flat)
        self.assertIn(("Inverted hammer", "倒锤子线", 0), pats)
        self.assertNotIn("Shooting star", [p[0] for p in pats])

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

    def test_bollinger_band_equality_is_neutral_in_signals_and_report(self):
        def row(close):
            return {"open": close, "high": close, "low": close, "close": close,
                    "open_time": 1700000000000, "close_time": 1700003599999,
                    "volume": 100.0, "quote_volume": 100.0,
                    "ma5": close, "ma10": close, "ma20": close,
                    "dif": 0.0, "dea": 0.0, "macd": 0.0, "rsi14": 50.0,
                    "boll_up": 101.0, "boll_mid": 100.0, "boll_low": 99.0}
        rows = [row(100.0), row(100.0), row(101.0)]
        signals = {x["name"]: x for x in ka.compute_signals(rows)}
        self.assertEqual(signals["Bollinger Bands"]["direction"], 0)
        self.assertIn("at upper band", signals["Bollinger Bands"]["detail"])
        rows[-1] = row(99.0)
        signals = {x["name"]: x for x in ka.compute_signals(rows)}
        self.assertEqual(signals["Bollinger Bands"]["direction"], 0)
        self.assertIn("at lower band", signals["Bollinger Bands"]["detail"])
        for value, label in ((101.0, "at upper band"), (99.0, "at lower band"),
                             (100.0, "at midline")):
            rows = [row(100.0), row(100.0), row(value)]
            rows = ka.add_indicators(rows)
            rows[-1]["boll_up"], rows[-1]["boll_mid"], rows[-1]["boll_low"] = 101.0, 100.0, 99.0
            a = ka.build_analysis(rows, "BTCUSDT", "1h")
            buf = io.StringIO()
            with redirect_stdout(buf):
                ka.print_report(a, "en")
            self.assertIn(label, buf.getvalue())

    def test_report_and_errors_strip_terminal_control_characters(self):
        rows = ka.add_indicators(make_rows())
        a = ka.build_analysis(rows, "BTCUSDT\x1b[31m", "1h")
        self.assertEqual(a["symbol"], "BTCUSDT [31M")
        self.assertEqual(ka.sanitize_terminal("a\x1b[31m\n\u202eb"), "a [31m  b")

    def test_short_history_report_handles_missing_ma60(self):
        rows = ka.add_indicators(make_rows(30))
        a = ka.build_analysis(rows, "BTCUSDT", "1h")
        for lang in ("en", "zh"):
            buf = io.StringIO()
            with redirect_stdout(buf):
                ka.print_report(a, lang)
            self.assertIn("MA60: N/A", buf.getvalue())

    def test_short_history_advice_does_not_reference_missing_ma20(self):
        rows = ka.add_indicators(make_rows(10))
        self.assertIsNone(rows[-1]["ma20"])
        for direction in (3, -2):
            with mock.patch.object(ka, "compute_signals",
                                   return_value=[{"direction": direction}]):
                a = ka.build_analysis(rows, "BTCUSDT", "1h")
            self.assertNotIn("MA20", a["advice"])
            self.assertNotIn("MA20", a["advice_zh"])
        self.assertIn("disclaimer", a)

    def test_ma20_advice_only_when_price_is_on_the_correct_side(self):
        rows = ka.add_indicators(make_rows(100))
        close = rows[-1]["close"]
        cases = [
            (3, close - 1, True, "stop below MA20", "MA20"),
            (3, close, False, "recent support", "支撑位"),
            (3, close + 1, False, "recent support", "支撑位"),
            (-2, close + 1, True, "exit above MA20", "MA20"),
            (-2, close, False, "recent resistance", "阻力位"),
            (-2, close - 1, False, "recent resistance", "阻力位"),
        ]
        for direction, ma20, uses_ma20, en_text, zh_text in cases:
            rows[-1]["ma20"] = ma20
            with mock.patch.object(ka, "compute_signals",
                                   return_value=[{"direction": direction}]):
                a = ka.build_analysis(rows, "BTCUSDT", "1h")
            if uses_ma20:
                self.assertIn(en_text, a["advice"], (direction, ma20))
                self.assertIn(zh_text, a["advice_zh"], (direction, ma20))
            else:
                self.assertNotIn("MA20", a["advice"], (direction, ma20))
                self.assertNotIn("MA20", a["advice_zh"], (direction, ma20))
                self.assertIn(en_text, a["advice"], (direction, ma20))
                self.assertIn(zh_text, a["advice_zh"], (direction, ma20))

    def test_report_and_json_carry_disclaimer(self):
        rows = ka.add_indicators(make_rows())
        a = ka.build_analysis(rows, "BTCUSDT", "1h")
        self.assertIn("not investment advice", a["disclaimer"])
        self.assertIn("不构成投资建议", a["disclaimer_zh"])
        for lang in ("en", "zh"):
            buf = io.StringIO()
            with redirect_stdout(buf):
                ka.print_report(a, lang)
            self.assertIn("not investment advice" if lang == "en" else "不构成投资建议",
                          buf.getvalue())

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

    def test_chart_saved_path_is_sanitized_for_terminal(self):
        rows = make_rows(80)
        evil_path = os.path.join(tempfile.gettempdir(), "chart\x1b[31m\u202e.png")
        for json_mode in (False, True):
            argv = ["kline_analyzer.py", "--limit", "80"]
            if json_mode:
                argv.append("--json")
            argv += ["--output", evil_path]
            buf, err = io.StringIO(), io.StringIO()
            with mock.patch.object(ka, "fetch_klines", return_value=[dict(r) for r in rows]), \
                    mock.patch.object(ka, "plot_chart", return_value=True) as plot, \
                    mock.patch.object(sys, "argv", argv), \
                    redirect_stdout(buf), redirect_stderr(err):
                ka.main()
            self.assertEqual(plot.call_args[0][3], evil_path)
            shown = err.getvalue() if json_mode else buf.getvalue()
            self.assertIn("Chart saved:", shown)
            self.assertNotIn("\x1b", shown)
            self.assertNotIn("\u202e", shown)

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

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib not installed")
    def test_plot_keeps_mkstemp_descriptor_open_for_savefig(self):
        import matplotlib.figure
        seen = {}

        def spy(fig, fname, *a, **kw):
            seen["filelike"] = hasattr(fname, "fileno") and hasattr(fname, "write")
            seen["open"] = not getattr(fname, "closed", True)
            fname.write(b"\x89PNG\r\n\x1a\n")

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(matplotlib.figure.Figure, "savefig", spy):
            out = os.path.join(tmp, "chart.png")
            rows = ka.add_indicators(make_rows(30))
            self.assertTrue(ka.plot_chart(rows, "BTCUSDT", "1h", out))
            self.assertTrue(seen.get("filelike"))
            self.assertTrue(seen.get("open"))

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib not installed")
    def test_chart_colors_match_report_green_up_red_down(self):
        import matplotlib.colors
        import matplotlib.figure
        captured = {}

        def spy(fig, fname, *a, **kw):
            captured["fig"] = fig
            fname.write(b"\x89PNG\r\n\x1a\n")

        rows = ka.add_indicators(make_rows(12))
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(matplotlib.figure.Figure, "savefig", spy):
            out = os.path.join(tmp, "chart.png")
            self.assertTrue(ka.plot_chart(rows, "BTCUSDT", "1h", out))
        candle_ax, volume_ax = captured["fig"].axes
        up_rgba = matplotlib.colors.to_rgba("#2ca02c")
        down_rgba = matplotlib.colors.to_rgba("#d62728")
        self.assertIn(True, [r["close"] >= r["open"] for r in rows])
        self.assertIn(False, [r["close"] >= r["open"] for r in rows])
        for i, r in enumerate(rows):
            expected = up_rgba if r["close"] >= r["open"] else down_rgba
            self.assertEqual(tuple(candle_ax.patches[i].get_facecolor()), expected, i)
            self.assertEqual(tuple(volume_ax.patches[i].get_facecolor()), expected, i)

    def test_default_chart_path_stays_inside_charts_directory(self):
        charts = os.path.join(os.getcwd(), "charts")
        cases = [
            ("../../outside", "1d", "OUTSIDE_1d.png"),
            ("..\\..\\outside", "1h", "OUTSIDE_1h.png"),
            ("BTC/USDT", "../../evil", "BTC_USDT_evil.png"),
            ("", "", "SYMBOL_INTERVAL.png"),
        ]
        for symbol, interval, expected_name in cases:
            path = ka.default_chart_path(symbol, interval)
            self.assertEqual(os.path.dirname(os.path.abspath(path)), charts, symbol)
            self.assertEqual(os.path.basename(path), expected_name, symbol)
        self.assertEqual(os.path.basename(ka.default_chart_path("btcusdt", "1d")),
                         "BTCUSDT_1d.png")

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
    def test_backtest_rejects_invalid_fee(self):
        for bad in (-1, -0.1, float("nan"), float("inf"), 10000, 20000, "abc"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                backtest.run_backtest(make_rows(100), fee_bps=bad)
        res = backtest.run_backtest(make_rows(100), fee_bps=0)
        self.assertEqual(res["fee_bps"], 0)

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

    def test_backtest_rejects_conflicting_thresholds(self):
        for enter, exit_at in ((0, 0), (-1, 2), (2, 2), (-5, 5)):
            with self.assertRaises(ValueError, msg=(enter, exit_at)):
                backtest.run_backtest(make_rows(100), enter=enter, exit_at=exit_at)
        res = backtest.run_backtest(make_rows(100), enter=2, exit_at=-1)
        self.assertEqual(res["enter_score"], 2)
        self.assertEqual(res["exit_score"], -1)

    def test_backtest_deducts_final_exit_fee(self):
        rows = make_rows(100)
        for r in rows:
            r["open"] = r["high"] = r["low"] = r["close"] = 100.0
        with mock.patch.object(backtest, "compute_signals", return_value=[{"direction": 5}]):
            res = backtest.run_backtest(rows, fee_bps=10, enter=2, exit_at=-1)
        self.assertEqual(res["trades"], 1)
        self.assertEqual(res["strategy_return_pct"], -0.2)
        self.assertEqual(res["avg_trade_pct"], -0.2)

    def test_backtest_uses_multiplicative_fees(self):
        rows = make_rows(100)
        for r in rows:
            r["open"] = r["high"] = r["low"] = r["close"] = 100.0
        with mock.patch.object(backtest, "compute_signals", return_value=[{"direction": 5}]):
            res = backtest.run_backtest(rows, fee_bps=1000, enter=2, exit_at=-1)
        self.assertAlmostEqual(res["strategy_return_pct"], -19.0)
        self.assertAlmostEqual(res["avg_trade_pct"], -19.0)

    def test_backtest_drawdown_includes_entry_fee_before_next_bar_return(self):
        rows = make_rows(90)
        for idx, r in enumerate(rows):
            close = 100.0
            if idx == 61:
                close = 90.0
            elif idx > 61 and idx < 71:
                close = 90.0
            elif idx >= 71:
                close = 108.0
            r["open"] = r["high"] = r["low"] = r["close"] = close

        def signals(rows_arg, idx=None):
            score = 5 if idx in (60, 70) else -5 if idx == 61 else 0
            return [{"direction": score}]

        with mock.patch.object(backtest, "compute_signals", side_effect=signals):
            res = backtest.run_backtest(rows, fee_bps=1000, enter=2, exit_at=-1)
        self.assertAlmostEqual(res["max_drawdown_pct"], -34.39, places=2)

    def test_backtest_excludes_still_forming_candle(self):
        rows = make_rows(100)
        rows[-1]["open_time"] = int(time.time() * 1000) + 3600000
        rows[-1]["close_time"] = rows[-1]["open_time"] + 3599999
        res = backtest.run_backtest(rows, fee_bps=10, enter=2, exit_at=-1)
        self.assertEqual(res["end"], rows[-2]["open_time"])


class TestRequestJson(unittest.TestCase):
    class _Resp:
        def __init__(self, payload):
            self.payload = payload
            self._buf = json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, size=-1):
            if size is None or size < 0:
                data, self._buf = self._buf, b""
                return data
            data, self._buf = self._buf[:size], self._buf[size:]
            return data

    def _http_error(self, code, body, headers=None):
        return urllib.error.HTTPError(
            "https://example.test", code, "error", headers or {}, io.BytesIO(body.encode("utf-8")))

    def test_rate_limit_honors_retry_after_and_fails_over(self):
        err = self._http_error(429, '{"msg":"Too many requests"}', {"Retry-After": "1"})
        with mock.patch.object(ka.urllib.request, "urlopen",
                               side_effect=[err, self._Resp({"ok": True})]) as up, \
                mock.patch.object(ka.time, "sleep") as sleep:
            out = ka._request_json(["https://a.test", "https://b.test"], "/x", {"k": "v"})
        self.assertEqual(out, {"ok": True})
        self.assertEqual(up.call_count, 2)
        sleep.assert_called_once_with(1.0)

    def test_rate_limit_retry_after_over_cap_does_not_retry(self):
        err = self._http_error(418, '{"msg":"banned"}', {"Retry-After": "120"})
        with mock.patch.object(ka.urllib.request, "urlopen",
                               side_effect=[err, self._Resp({"ok": True})]) as up, \
                mock.patch.object(ka.time, "sleep") as sleep:
            with self.assertRaises(RuntimeError) as ctx:
                ka._request_json(["https://a.test", "https://b.test"], "/x", {})
        self.assertEqual(up.call_count, 1)
        sleep.assert_not_called()
        self.assertIn("HTTP 418", str(ctx.exception))
        self.assertIn("Retry-After 120s exceeds", str(ctx.exception))

    def test_rate_limit_without_header_uses_default_delay_before_failover(self):
        err = self._http_error(429, '{"msg":"Too many requests"}')
        with mock.patch.object(ka.urllib.request, "urlopen",
                               side_effect=[err, self._Resp({"ok": True})]), \
                mock.patch.object(ka.time, "sleep") as sleep:
            out = ka._request_json(["https://a.test", "https://b.test"], "/x", {})
        self.assertEqual(out, {"ok": True})
        sleep.assert_called_once_with(ka.DEFAULT_RETRY_DELAY_SECONDS)

    def test_rate_limit_retries_single_host_after_retry_after(self):
        err = self._http_error(429, '{"msg":"slow down"}', {"Retry-After": "1"})
        with mock.patch.object(ka.urllib.request, "urlopen",
                               side_effect=[err, self._Resp({"ok": True})]) as up, \
                mock.patch.object(ka.time, "sleep") as sleep:
            out = ka._request_json(["https://a.test"], "/x", {})
        self.assertEqual(out, {"ok": True})
        self.assertEqual(up.call_count, 2)
        sleep.assert_called_once_with(1.0)

    def test_rate_limit_accepts_http_date_retry_after(self):
        delay = ka._retry_after_seconds({"Retry-After": "Wed, 21 Oct 2099 07:28:00 GMT"})
        self.assertGreater(delay, ka.MAX_RETRY_AFTER_SECONDS)
        self.assertIsNone(ka._retry_after_seconds({"Retry-After": "not-a-date"}))

    def test_error_message_control_characters_are_sanitized(self):
        err = self._http_error(400, '{"msg":"bad\\u001b[31m stuff\\nnext"}')
        with mock.patch.object(ka.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                ka._request_json(["https://a.test"], "/x", {})
        text = str(ctx.exception)
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\n", text)
        self.assertIn("bad [31m stuff next", text)

    def test_rate_limit_error_keeps_api_message(self):
        err = self._http_error(429, '{"msg":"Too many requests; IP banned"}')
        with mock.patch.object(ka.urllib.request, "urlopen", side_effect=err), \
                mock.patch.object(ka.time, "sleep") as sleep:
            with self.assertRaises(RuntimeError) as ctx:
                ka._request_json(["https://a.test"], "/x", {})
        self.assertIn("HTTP 429", str(ctx.exception))
        self.assertIn("IP banned", str(ctx.exception))
        sleep.assert_not_called()

    def test_oversized_success_body_is_rejected_before_parsing(self):
        resp = self._Resp({"ok": True})
        with mock.patch.object(ka.urllib.request, "urlopen", side_effect=[resp]), \
                mock.patch.object(ka, "MAX_RESPONSE_BYTES", 5):
            with self.assertRaises(RuntimeError) as ctx:
                ka._request_json(["https://a.test"], "/x", {})
        self.assertIn("exceeds 5 bytes", str(ctx.exception))

    def test_oversized_error_body_is_bounded(self):
        err = self._http_error(429, "x" * 500)
        with mock.patch.object(ka.urllib.request, "urlopen", side_effect=err), \
                mock.patch.object(ka, "MAX_ERROR_BYTES", 16):
            with self.assertRaises(RuntimeError) as ctx:
                ka._request_json(["https://a.test"], "/x", {})
        self.assertIn("HTTP 429", str(ctx.exception))

    def test_fetch_klines_validates_record_count_and_shape(self):
        def record(i):
            return [1700000000000 + i * 60000, "100", "101", "99", "100.5",
                    "12", 1700000060000 + i * 60000, "1234", 5]

        with mock.patch.object(ka, "_request_json", return_value=[record(0)]):
            rows = ka.fetch_klines("BTCUSDT", "1m", limit=1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["close"], 100.5)

        for payload in ({}, [], [record(0), record(1)], [["partial"]]):
            with mock.patch.object(ka, "_request_json", return_value=payload):
                with self.assertRaises(RuntimeError, msg=repr(payload)):
                    ka.fetch_klines("BTCUSDT", "1m", limit=1)

    def test_read_bounded_stops_at_limit_plus_one(self):
        class Stream:
            def __init__(self):
                self.calls = []

            def read(self, n):
                self.calls.append(n)
                return b"a" * n

        stream = Stream()
        with self.assertRaises(ValueError):
            ka._read_bounded(stream, 100)
        self.assertEqual(sum(stream.calls), 101)
        self.assertTrue(all(n <= 65536 for n in stream.calls))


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

    def test_text_shows_unfinished_status_and_futures(self):
        rows = ka.add_indicators(make_rows())
        analysis = ka.build_analysis(rows, "BTCUSDT", "1h")
        analysis["unfinished"] = True
        analysis["futures"] = {
            "funding_rate": 0.0001,
            "open_interest": 1000.0,
            "open_interest_change_24h_pct": 1.5,
        }
        argv = ["multi_timeframe.py", "--timeframes", "1h", "--lang", "zh", "--futures"]
        buf = io.StringIO()
        with mock.patch.object(mt, "analyze_stock", return_value=analysis), \
                mock.patch.object(sys, "argv", argv), redirect_stdout(buf):
            mt.main()
        out = buf.getvalue()
        self.assertIn("未收盘", out)
        self.assertIn("临时数据", out)
        self.assertIn("资金费率 +0.0100%", out)
        self.assertIn("持仓量 1,000.00", out)

    def test_partial_timeframe_failure_exits_nonzero(self):
        rows = ka.add_indicators(make_rows())
        analysis = ka.build_analysis(rows, "BTCUSDT", "1h")
        argv = ["multi_timeframe.py", "--timeframes", "1h,4h"]
        buf, err = io.StringIO(), io.StringIO()
        with mock.patch.object(mt, "analyze_stock",
                               side_effect=[analysis, RuntimeError("boom")]), \
                mock.patch.object(sys, "argv", argv), \
                redirect_stdout(buf), redirect_stderr(err), \
                self.assertRaises(SystemExit) as ctx:
            mt.main()
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("FAILED 4h: boom", err.getvalue())
        self.assertIn("Partial result: 1 ok / 1 failed", err.getvalue())
        self.assertIn("Combined score", buf.getvalue())


class TestBatchAnalyze(unittest.TestCase):
    def test_text_shows_candle_and_futures(self):
        rows = ka.add_indicators(make_rows())
        analysis = ka.build_analysis(rows, "BTCUSDT", "1h")
        analysis["unfinished"] = True
        analysis["futures"] = {
            "funding_rate": 0.0001,
            "open_interest": 1000.0,
            "open_interest_change_24h_pct": 1.5,
        }
        argv = ["batch_analyze.py", "BTCUSDT", "--futures"]
        buf = io.StringIO()
        with mock.patch.object(ba, "analyze_stock", return_value=analysis), \
                mock.patch.object(sys, "argv", argv), redirect_stdout(buf), \
                self.assertRaises(SystemExit):
            ba.main()
        out = buf.getvalue()
        self.assertIn("candle: unfinished", out)
        self.assertIn("futures: funding +0.0100%", out)
        self.assertIn("OI 1,000.00", out)
        self.assertIn("not investment advice", out)
        self.assertIn("disclaimer", analysis)

    def test_realtime_price_is_labeled_separately_from_close(self):
        rows = ka.add_indicators(make_rows())
        analysis = ka.build_analysis(
            rows, "BTCUSDT", "1h",
            realtime={"price": 777.0, "change_pct": 1.2, "high": 780.0,
                      "low": 770.0, "volume": 100.0, "quote_volume": 12340.0},
        )
        argv = ["batch_analyze.py", "BTCUSDT", "--realtime"]
        buf = io.StringIO()
        with mock.patch.object(ba, "analyze_stock", return_value=analysis), \
                mock.patch.object(sys, "argv", argv), redirect_stdout(buf), \
                self.assertRaises(SystemExit):
            ba.main()
        out = buf.getvalue()
        close = f"{analysis['indicators']['close']:,.4g}"
        self.assertIn(f"close {close}", out)
        self.assertIn("last 777", out)
        self.assertNotIn("close 777", out)

    def test_partial_symbol_failure_exits_nonzero(self):
        rows = ka.add_indicators(make_rows())
        analysis = ka.build_analysis(rows, "BTCUSDT", "1h")
        argv = ["batch_analyze.py", "BTCUSDT", "NOPEUSDT"]
        buf, err = io.StringIO(), io.StringIO()
        with mock.patch.object(ba, "analyze_stock",
                               side_effect=[analysis, RuntimeError("bad symbol")]), \
                mock.patch.object(sys, "argv", argv), \
                redirect_stdout(buf), redirect_stderr(err), \
                self.assertRaises(SystemExit) as ctx:
            ba.main()
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("FAILED NOPEUSDT: bad symbol", err.getvalue())
        self.assertIn("Done: 1 ok / 1 failed", err.getvalue())


if __name__ == "__main__":
    unittest.main()

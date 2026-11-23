import unittest

from scripts.update_free_models import (
    _is_zero_price,
    _text_price_rows,
    _table_price_rows,
    has_zero_input_and_output_prices,
    discover_catalog,
)


class PriceParsingTests(unittest.TestCase):
    def test_free_rows_are_zero(self):
        html = """
        <h2>在线推理价格</h2>
        <table>
          <tr><td>输入 tokens</td><td>免费 / M Tokens</td><td>—</td></tr>
          <tr><td>输出 tokens</td><td>¥ 0.00 / M Tokens</td><td>—</td></tr>
        </table>
        <h2>规格与能力</h2>
        """
        self.assertTrue(has_zero_input_and_output_prices(html))

    def test_paid_output_is_excluded(self):
        html = """
        <h2>在线推理价格</h2>
        <table>
          <tr><td>输入 tokens</td><td>¥ 0.00 / M Tokens</td></tr>
          <tr><td>输出 tokens</td><td>¥ 0.10 / M Tokens</td></tr>
        </table>
        <h2>规格与能力</h2>
        """
        self.assertFalse(has_zero_input_and_output_prices(html))

    def test_missing_output_price_is_excluded(self):
        html = """
        <h2>在线推理价格</h2>
        <table><tr><td>输入 tokens</td><td>免费</td></tr></table>
        <h2>规格与能力</h2>
        """
        self.assertFalse(has_zero_input_and_output_prices(html))

    def test_all_tiers_must_be_zero(self):
        html = """
        <h2>在线推理价格</h2>
        <table>
          <tr><td>输入 tokens</td><td>¥ 0.00 / M Tokens</td></tr>
          <tr><td>输入 tokens</td><td>¥ 0.10 / M Tokens</td></tr>
          <tr><td>输出 tokens</td><td>免费</td></tr>
        </table>
        <h2>规格与能力</h2>
        """
        self.assertFalse(has_zero_input_and_output_prices(html))

    def test_plain_text_fallback(self):
        text = "在线推理价格 输入 tokens ¥ 0.00 / M Tokens 输出 tokens 免费 规格与能力"
        inputs, outputs = _text_price_rows(text)
        self.assertTrue(inputs and outputs)
        self.assertTrue(_is_zero_price(inputs[0]))
        self.assertTrue(_is_zero_price(outputs[0]))

    def test_discover_model_detail_link(self):
        html = '<a href="/models/deepseek-ai%2FDeepSeek-V4-Flash">Details</a>'
        models, pages = discover_catalog(html, "https://www.siliconflow.cn/models")
        self.assertIn("deepseek-ai/DeepSeek-V4-Flash", models)
        self.assertEqual(pages, set())


if __name__ == "__main__":
    unittest.main()

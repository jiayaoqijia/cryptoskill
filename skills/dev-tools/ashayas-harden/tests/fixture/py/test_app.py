import unittest
import app


class T(unittest.TestCase):
    def test_hash_stable(self):
        self.assertEqual(app.hash_password("pw"), app.hash_password("pw"))

    def test_ctx(self):
        self.assertIsNotNone(app.client_context())


if __name__ == "__main__":
    unittest.main()

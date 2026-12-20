"""build_user_message가 history를 <history> 블록으로 만드는지 확인한다 (CM71-89).

LLM을 부르지 않는다. 실행: python -m unittest app.tests.leeaain.test_history_message
"""

import unittest

from app.llm.prompt_loader import build_user_message


class BuildUserMessageTest(unittest.TestCase):
    def test_without_history_sends_only_user_input(self):
        expected = "<user_input>\n포유류야?\n</user_input>"
        self.assertEqual(build_user_message("포유류야?"), expected)
        self.assertEqual(build_user_message("포유류야?", None), expected)
        self.assertEqual(build_user_message("포유류야?", []), expected)

    def test_history_block_comes_before_user_input_in_order(self):
        history = [
            {"question": "포유류야?", "answer": "YES"},
            {"question": "얼룩말이야?", "answer": "NO"},
            {"question": "어떤 색이야?", "answer": "UNANSWERABLE"},
        ]
        self.assertEqual(
            build_user_message("그럼 목이 길어?", history),
            "<history>\n"
            "1. 포유류야? → YES\n"
            "2. 얼룩말이야? → NO\n"
            "3. 어떤 색이야? → UNANSWERABLE\n"
            "</history>\n"
            "<user_input>\n그럼 목이 길어?\n</user_input>",
        )

    def test_old_key_names_are_rejected(self):
        with self.assertRaises(KeyError):
            build_user_message("그럼 목이 길어?", [{"content": "포유류야?", "reply": "YES"}])


if __name__ == "__main__":
    unittest.main()

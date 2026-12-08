import unittest

from osint_bot.modules.stories.domain.story_commands import (
    filter_new_story_ids,
    parse_command,
    parse_target_arg,
    validate_command,
)


class TestStoryCommands(unittest.TestCase):
    def test_parse_add_username(self):
        parsed = parse_command(".add @example_user")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.command, "add")
        self.assertEqual(parsed.raw_arg, "@example_user")

    def test_parse_add_user_id(self):
        parsed = parse_command(".add 7046040536")
        self.assertIsNotNone(parsed)
        target = parse_target_arg(parsed.raw_arg)
        self.assertEqual(target.target_key, "id:7046040536")
        self.assertEqual(target.target_id, 7046040536)

    def test_parse_list(self):
        parsed = parse_command(".list")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.command, "list")
        self.assertIsNone(validate_command(parsed))

    def test_invalid_command(self):
        self.assertIsNone(parse_command("hello"))

    def test_invalid_target(self):
        parsed = parse_command(".add invalid-name")
        self.assertIsNotNone(parsed)
        self.assertIsNotNone(validate_command(parsed))

    def test_filter_new_story_ids(self):
        story_ids = [10, 5, 12, 8]
        result = filter_new_story_ids(story_ids, last_story_id=8)
        self.assertEqual(result, [10, 12])

    def test_filter_new_story_ids_none(self):
        self.assertEqual(filter_new_story_ids([1, 2, 3], 99), [])


if __name__ == "__main__":
    unittest.main()

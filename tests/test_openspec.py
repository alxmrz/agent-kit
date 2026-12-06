"""Юнит-тесты `kit.openspec`: дополнение `openspec/config.yaml` и файлы схемы."""

from __future__ import annotations

import pathlib
import unittest

from kit import openspec
from tests.support import TempDirTestCase

TEMPLATE = """\
schema: alxmrz_spec_schema

# Контекст проекта.
context: |
  Строка контекста.

# Правила артефактов.
rules:
  proposal:
    - "правило proposal"
  specs:
    - "правило specs"

# Подсказки операций.
operations:
  apply:
    guidance:
      - "совет apply"
  archive:
    guidance:
      - "совет archive"
"""


def merge(text: str) -> openspec.ConfigMerge:
    return openspec.merge_config(text, TEMPLATE)


class SectionParsingTests(unittest.TestCase):
    def test_sections_split_by_top_level_keys(self) -> None:
        parsed = openspec.sections(TEMPLATE.splitlines())
        self.assertEqual(
            [section.key for section in parsed],
            ["schema", "context", "rules", "operations"],
        )

    def test_comment_above_key_belongs_to_section(self) -> None:
        parsed = openspec.sections(TEMPLATE.splitlines())
        context = [section for section in parsed if section.key == "context"][0]
        self.assertEqual(context.lines[0], "# Контекст проекта.")

    def test_indented_keys_are_not_top_level(self) -> None:
        parsed = openspec.sections(["rules:", "  proposal:", "    - x"])
        self.assertEqual([section.key for section in parsed], ["rules"])


class EmptyConfigTests(unittest.TestCase):
    def test_empty_text_gets_every_block(self) -> None:
        result = merge("")
        self.assertEqual(result.status, openspec.OK)
        self.assertEqual(result.added, ["schema", "context", "rules", "operations"])
        self.assertIn("schema: alxmrz_spec_schema", result.text)

    def test_only_comments_gets_every_block(self) -> None:
        result = merge("# только комментарий\n")
        self.assertIn("# только комментарий", result.text)
        self.assertEqual(result.added, ["schema", "context", "rules", "operations"])

    def test_result_has_single_trailing_newline(self) -> None:
        result = merge("")
        self.assertTrue(result.text.endswith("\n"))
        self.assertFalse(result.text.endswith("\n\n"))


class AppendTests(unittest.TestCase):
    def test_missing_blocks_appended(self) -> None:
        result = merge("schema: mvp\n")
        self.assertEqual(result.added, ["context", "rules", "operations"])
        self.assertIn("schema: mvp", result.text)
        self.assertIn("контекст", result.text.lower())

    def test_nested_rules_are_merged_into_existing_block(self) -> None:
        source = 'schema: mvp\nrules:\n  proposal:\n    - "моё"\n'
        result = merge(source)
        self.assertIn("rules.specs", result.added)
        self.assertNotIn("rules.proposal", result.added)
        self.assertIn('- "моё"', result.text)

    def test_nested_operations_are_merged(self) -> None:
        source = "operations:\n  apply:\n    guidance:\n      - \"моё\"\n"
        result = merge(source)
        self.assertIn("operations.archive", result.added)
        self.assertNotIn("operations.apply", result.added)
        self.assertIn('"моё"', result.text)

    def test_indent_of_existing_block_is_reused(self) -> None:
        source = "rules:\n    proposal:\n        - \"моё\"\n"
        result = merge(source)
        self.assertIn("\n    specs:\n", result.text)
        self.assertIn('\n        - "правило specs"', result.text)

    def test_empty_block_gets_template_indent(self) -> None:
        result = merge("rules:\n")
        self.assertTrue(result.text.startswith("rules:\n  proposal:\n"))
        self.assertNotIn("\nrules:\nproposal:\n", result.text)


class PreserveTests(unittest.TestCase):
    def test_existing_schema_not_replaced(self) -> None:
        result = merge("schema: spec-driven\n")
        self.assertIn("schema: spec-driven", result.text)
        self.assertNotIn("schema: alxmrz_spec_schema", result.text)

    def test_existing_schema_warning_has_replacement(self) -> None:
        result = merge("schema: spec-driven\n")
        self.assertEqual(result.status, openspec.PARTIAL)
        self.assertTrue(any("schema: alxmrz_spec_schema" in line for line in result.warnings))

    def test_own_schema_value_kept(self) -> None:
        result = merge("schema: mvp\nrules: {}\n")
        self.assertIn("schema: mvp", result.text)

    def test_existing_block_scalar_not_rewritten(self) -> None:
        source = "schema: mvp\ncontext: |\n  мой контекст\n"
        result = merge(source)
        self.assertIn("мой контекст", result.text)
        self.assertNotIn("Строка контекста", result.text)
        self.assertFalse(any("context" in line for line in result.warnings))

    def test_comments_preserved(self) -> None:
        source = "# мой заголовок\nschema: mvp\n"
        result = merge(source)
        self.assertIn("# мой заголовок", result.text)

    def test_crlf_preserved(self) -> None:
        source = 'schema: mvp\r\nrules:\r\n  proposal:\r\n    - "моё"\r\n'
        result = merge(source)
        self.assertNotIn("\n", result.text.replace("\r\n", ""))
        self.assertIn("rules.specs", result.added)

    def test_unsupported_inline_rules_reported(self) -> None:
        result = merge("rules: {}\n")
        self.assertEqual(result.status, openspec.PARTIAL)
        self.assertTrue(any("rules" in line for line in result.warnings))

    def test_schema_comment_not_part_of_value(self) -> None:
        result = merge("schema: spec-driven  # заметка\n")
        self.assertIn("schema: spec-driven  # заметка", result.text)
        self.assertFalse(any("spec-driven  #" in line for line in result.warnings))

    def test_quoted_own_schema_value_kept_without_warning(self) -> None:
        result = merge('schema: "alxmrz_spec_schema"\n')
        self.assertEqual(result.warnings, [])
        self.assertIn('schema: "alxmrz_spec_schema"', result.text)

    def test_key_with_trailing_comment_still_merged(self) -> None:
        result = merge("rules:  # мои правила\n  proposal:\n    - \"x\"\n")
        self.assertIn("rules.specs", result.added)
        self.assertIn("rules:  # мои правила", result.text)

    def test_unsupported_block_not_changed(self) -> None:
        source = "rules: {}\n"
        result = merge(source)
        self.assertIn("rules: {}", result.text)
        self.assertNotIn("правило specs", result.text)

    def test_top_level_list_not_extended(self) -> None:
        source = "- a\n- b\n"
        result = merge(source)
        self.assertEqual(result.status, openspec.PARTIAL)
        self.assertEqual(result.text, source)
        self.assertEqual(result.added, [])

    def test_top_level_scalar_not_extended(self) -> None:
        source = "just a scalar\n"
        result = merge(source)
        self.assertEqual(result.text, source)
        self.assertTrue(any("отображение" in line for line in result.warnings))

    def test_tab_indent_not_extended(self) -> None:
        source = "rules:\n\tproposal:\n\t\t- \"x\"\n"
        result = merge(source)
        self.assertIn("\tproposal:", result.text)
        self.assertNotIn("  specs:", result.text)
        self.assertTrue(any("rules" in line for line in result.warnings))

    def test_folded_context_not_extended(self) -> None:
        source = "context: >\n  свой текст\n"
        result = merge(source)
        self.assertIn("свой текст", result.text)
        self.assertNotIn("Строка контекста", result.text)


class IdempotencyTests(unittest.TestCase):
    def test_template_merges_to_itself(self) -> None:
        result = merge(TEMPLATE)
        self.assertEqual(result.text, TEMPLATE)
        self.assertEqual(result.added, [])

    def test_second_merge_changes_nothing(self) -> None:
        first = merge("schema: mvp\n")
        second = merge(first.text)
        self.assertEqual(second.text, first.text)
        self.assertEqual(second.added, [])

    def test_complete_config_without_trailing_newline_untouched(self) -> None:
        source = TEMPLATE.rstrip("\n")
        result = merge(source)
        self.assertEqual(result.text, source)
        self.assertEqual(result.added, [])

    def test_trailing_blank_lines_do_not_trigger_rewrite(self) -> None:
        source = TEMPLATE + "\n\n"
        result = merge(source)
        self.assertEqual(result.text, source)
        self.assertEqual(result.added, [])


class SchemaSourcesTests(TempDirTestCase):
    def make_snippets(self) -> pathlib.Path:
        root = self.new_dir("snippets") / "openspec" / "schemas" / openspec.SCHEMA_NAME
        files = {
            "schema.yaml": "name: alxmrz_spec_schema\n",
            "templates/proposal.md": "# Proposal\n",
            ".gitkeep": "",
        }
        for rel, text in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root.parents[2]

    def test_sources_skip_dotfiles_and_sort(self) -> None:
        snippets = self.make_snippets()
        sources = openspec.schema_sources(snippets)
        self.assertEqual(
            [rel for _, rel in sources],
            [
                f"{openspec.SCHEMAS_REL}/schema.yaml",
                f"{openspec.SCHEMAS_REL}/templates/proposal.md",
            ],
        )

    def test_missing_schema_dir_returns_empty(self) -> None:
        self.assertEqual(openspec.schema_sources(self.new_dir("empty")), [])

    def test_template_text_missing_returns_none(self) -> None:
        self.assertIsNone(openspec.template_text(self.new_dir("empty")))

    def test_template_text_returns_content(self) -> None:
        snippets = self.new_dir("snippets")
        path = snippets / "openspec" / "config.yaml"
        path.parent.mkdir(parents=True)
        path.write_text("schema: x\n", encoding="utf-8")
        self.assertEqual(openspec.template_text(snippets), "schema: x\n")


if __name__ == "__main__":
    unittest.main()

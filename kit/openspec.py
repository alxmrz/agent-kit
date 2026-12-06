"""OpenSpec-часть kit-а: локальная схема и дополнение `openspec/config.yaml`.

Схема копируется в `openspec/schemas/<SCHEMA_NAME>/` и принадлежит kit-у, поэтому
перезаписывается при обновлении. Конфиг проекта правится минимально: в него
дописываются только отсутствующие верхнеуровневые блоки (`schema`, `context`,
`rules`, `operations`) и отсутствующие подразделы `rules`/`operations`. Чужой
текст, порядок, комментарии, отступы и CRLF сохраняются. `schema:` у
существующего конфига не меняется никогда — даже если указывает на другую схему.

YAML разбирается построчно, без сторонних библиотек: структура конфига плоская
(два уровня), а полноценный парсер потянул бы зависимость и переформатировал
чужой файл.
"""

from __future__ import annotations

import pathlib
import re
from dataclasses import dataclass, field

SCHEMA_NAME = "alxmrz_spec_schema"
SCHEMAS_REL = f"openspec/schemas/{SCHEMA_NAME}"
CONFIG_REL = "openspec/config.yaml"

OK = "ok"
PARTIAL = "partial"

_TOP_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$")
_NESTED_KEY = re.compile(r"^(\s+)([A-Za-z_][A-Za-z0-9_-]*):(.*)$")


@dataclass
class Section:
    """Верхнеуровневый блок YAML: строка ключа, вложенные строки и границы."""

    key: str
    value: str
    start: int
    end: int
    lines: list[str] = field(default_factory=list)
    body: list[str] = field(default_factory=list)


@dataclass
class ConfigMerge:
    """Результат дополнения конфига.

    `added` — ключи (для `rules`/`operations` — `rules.specs`), которые не были
    найдены. Пустой список означает, что писать нечего. `warnings` — блоки,
    которые не удалось дополнить автоматически.
    """

    status: str
    text: str
    added: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _is_blank(line: str) -> bool:
    return not line.strip()


def _is_comment(line: str) -> bool:
    return line.lstrip().startswith("#")


def _unquote(value: str) -> str:
    """Снять простые кавычки со скаляра: `"mvp"` и `'mvp'` равны `mvp`."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _strip_comment(value: str) -> str:
    """Отрезать хвостовой комментарий YAML, не задевая `#` внутри кавычек."""
    quote: str | None = None
    for index, char in enumerate(value):
        if quote is not None:
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
            continue
        if char == "#" and (index == 0 or value[index - 1] in (" ", "\t")):
            return value[:index].rstrip()
    return value


def _is_empty_value(value: str) -> bool:
    """Пустое или встроенное значение YAML: дополнять построчно нечего."""
    return value in ("", "{}", "[]", "~", "null")


def _newline_of(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def section_starts(lines: list[str]) -> list[tuple[int, int, str, str]]:
    """Позиции верхнеуровневых ключей: (начало с комментариями, строка ключа, имя, значение)."""
    starts: list[tuple[int, int, str, str]] = []
    for index, line in enumerate(lines):
        if _is_comment(line):
            continue
        match = _TOP_KEY.match(line)
        if match is None:
            continue
        start = index
        # Комментарий прямо над ключом описывает этот блок и переезжает вместе с ним.
        while start > 0 and _is_comment(lines[start - 1]):
            start -= 1
        starts.append(
            (start, index, match.group(1), _unquote(_strip_comment(match.group(2).strip())))
        )
    return starts


def sections(lines: list[str]) -> list[Section]:
    """Разбиение YAML на верхнеуровневые блоки без хвостовых пустых строк."""
    starts = section_starts(lines)
    result: list[Section] = []
    for position, (start, key_index, key, value) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        block = lines[start:end]
        while block and _is_blank(block[-1]):
            block.pop()
        # Тело начинается после строки ключа, а не после комментариев над ним.
        body_start = key_index - start + 1
        result.append(
            Section(key, value, start, start + len(block), block, block[body_start:])
        )
    return result


def _nested(body: list[str]) -> tuple[list[tuple[str, list[str]]], int] | None:
    """Подразделы блока и их отступ; None — блок не является отображением.

    Блок-скаляр (`context: |`), встроенное значение (`rules: {}`) и списки
    верхнего уровня не поддерживаются: их структуру нельзя дополнить построчно.
    Табуляция в отступе тоже: YAML её запрещает, а смешивать её с пробелами при
    дописывании нельзя.
    """
    entries: list[tuple[str, list[str]]] = []
    indent: int | None = None
    current: list[str] | None = None
    for line in body:
        if _is_blank(line) or _is_comment(line):
            if current is not None:
                current.append(line)
            continue
        if line[:1] == "\t" or line.lstrip(" ")[:1] == "\t":
            return None
        match = _NESTED_KEY.match(line)
        if match is None:
            # Содержимое подраздела: продолжение списка или вложенного отображения.
            if current is None:
                return None
            current.append(line)
            continue
        width = len(match.group(1))
        if indent is None:
            indent = width
        if width < indent:
            return None
        if width > indent:
            if current is None:
                return None
            current.append(line)
            continue
        current = [line]
        entries.append((match.group(2), current))
    if indent is None:
        return [], 0
    # Хвостовые пустые строки не принадлежат подразделу.
    for _, block in entries:
        while block and _is_blank(block[-1]):
            block.pop()
    return entries, indent


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _entry_step(entry: list[str], key_indent: int, fallback: int) -> int:
    """Отступ содержимого одного подраздела относительно его ключа.

    Шаблон и чужой файл могут форматировать списки по-разному (2 и 4 пробела),
    поэтому дописываемый подраздел копирует отступ соседей, а не шаблона.
    """
    for line in entry[1:]:
        if _is_blank(line):
            continue
        return max(0, _indent_of(line) - key_indent)
    return fallback


def _reindent_entry(
    block: list[str],
    template_indent: int,
    key_indent: int,
    step: int,
    template_step: int,
) -> list[str]:
    """Переносит подраздел шаблона под отступ ключей и содержимого чужого файла.

    Если чужой файл форматирует вложенность шире шаблона (2 и 4 пробела на
    уровень), масштабируем весь блок, а не только первый уровень: иначе новый
    подраздел выглядит иначе, чем соседние.
    """
    if step == template_step or template_step <= 0:
        base = key_indent - template_indent
        return [
            line
            if _is_blank(line)
            else " " * max(0, _indent_of(line) + base) + line.lstrip(" ")
            for line in block
        ]

    factor = step // template_step if step % template_step == 0 else None
    result = []
    for line in block:
        if _is_blank(line):
            result.append(line)
            continue
        current = _indent_of(line)
        depth = current - template_indent
        if factor is not None:
            width = key_indent + depth * factor
        else:
            width = key_indent + depth + (step - template_step if depth > 0 else 0)
        result.append(" " * max(0, width) + line.lstrip(" "))
    return result


def _merge_nested(
    section: Section, template: Section
) -> tuple[list[str] | None, list[str], str]:
    """Дополняет подразделы существующего блока.

    Возвращает (строки блока или None, добавленные ключи, причина отказа).
    Пустая причина — блок либо дополнен, либо уже был полным.
    """
    if section.value:
        # `context: |` — блок-скаляр: он весь принадлежит проекту, дополнять
        # нечего и предупреждать не о чем. Встроенные `{}`/`[]` — другое дело.
        if section.value.startswith("|") or section.value.startswith(">"):
            return list(section.lines), [], ""
        return None, [], "встроенная структура"
    existing = _nested(section.body)
    source = _nested(template.body)
    if existing is None or source is None:
        return None, [], "структура не поддержана"
    entries, indent = existing
    template_entries, template_indent = source
    # Пустой блок (`rules:` без подразделов) читается как отступ 0. Дописывать
    # в него надо с отступом шаблона, иначе подразделы окажутся верхним уровнем.
    if not entries:
        indent = template_indent
    present = {name for name, _ in entries}
    template_step = 2
    if template_entries:
        template_step = _entry_step(template_entries[0][1], template_indent, 2)
    step = _entry_step(entries[0][1], indent, template_step) if entries else template_step
    missing = [
        (name, block)
        for name, block in template_entries
        if name not in present
    ]
    if not missing:
        return list(section.lines), [], ""

    # Отсутствующие подразделы вставляются в конец тела блока, а не после
    # хвостовых пустых строк: иначе к следующему блоку прилипает пустая строка.
    body = list(section.lines)
    insert_at = len(body)
    while insert_at > 1 and _is_blank(body[insert_at - 1]):
        insert_at -= 1
    inserted: list[str] = []
    for _, block in missing:
        inserted.extend(_reindent_entry(block, template_indent, indent, step, template_step))
    body[insert_at:insert_at] = inserted
    return body, [f"{section.key}.{name}" for name, _ in missing], ""


def _render(lines: list[str], newline: str) -> str:
    rendered = newline.join(lines)
    if rendered:
        rendered += newline
    return rendered


def _is_mapping(text: str) -> bool:
    """Верхний уровень YAML — отображение, а не список или скаляр.

    Список (`- a`) или голый скаляр дополнить блоками нельзя: получится
    синтаксически битый YAML. Такой файл не трогаем и просим поправить руками.
    """
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or _is_comment(line) or stripped == "---":
            continue
        return bool(_TOP_KEY.match(line))
    return True


def merge_config(text: str, template: str) -> ConfigMerge:
    """Дополняет конфиг проекта блоками шаблона. Ничего не удаляет и не меняет.

    Возвращает текст в переводах строк исходного файла: `splitlines()` знает про
    `\\r\\n`, но обратно сам его не соберёт, а конфиг с CRLF переписывать в LF
    нельзя.
    """
    newline = _newline_of(text)
    template_sections = sections(template.splitlines())
    if not template_sections:
        return ConfigMerge(OK, text)
    if not _is_mapping(text):
        return ConfigMerge(
            PARTIAL,
            text,
            [],
            [
                f"{CONFIG_REL}: верхний уровень — не отображение; "
                "допишите блоки из шаблона вручную"
            ],
        )

    lines = text.splitlines()
    current = {section.key: section for section in sections(lines)}

    replacements: list[tuple[int, int, list[str]]] = []
    appended: list[Section] = []
    added: list[str] = []
    warnings: list[str] = []

    for template_section in template_sections:
        existing_section = current.get(template_section.key)
        if existing_section is None:
            appended.append(template_section)
            added.append(template_section.key)
            continue
        # schema у существующего конфига принадлежит владельцу: не меняем.
        if template_section.key == "schema":
            if _is_empty_value(existing_section.value):
                warnings.append(
                    f"{CONFIG_REL}: schema пустой; впишите schema: {SCHEMA_NAME} вручную"
                )
            elif existing_section.value != SCHEMA_NAME:
                warnings.append(
                    f"{CONFIG_REL}: schema: {existing_section.value} оставлен как есть; "
                    f"чтобы включить схему kit-а, замените на: schema: {SCHEMA_NAME}"
                )
            continue
        merged, nested_added, reason = _merge_nested(existing_section, template_section)
        if merged is None:
            warnings.append(
                f"{CONFIG_REL}: блок {template_section.key}: {reason}, "
                "допишите правила из шаблона вручную"
            )
            continue
        if nested_added:
            replacements.append((existing_section.start, existing_section.end, merged))
            added.extend(nested_added)

    for start, end, merged in sorted(replacements, reverse=True):
        lines[start:end] = merged

    for template_section in appended:
        while lines and _is_blank(lines[-1]):
            lines.pop()
        if lines:
            lines.append("")
        lines.extend(template_section.lines)

    # Без добавленных ключей файл не переписывается вовсе: лишний перевод
    # строки в конце — тоже дифф, а дописывать было нечего.
    if not added:
        status = PARTIAL if warnings else OK
        return ConfigMerge(status, text, [], warnings)
    return ConfigMerge(PARTIAL if warnings else OK, _render(lines, newline), added, warnings)


def template_text(snippets_dir: pathlib.Path) -> str | None:
    """Фрагмент конфига из kit-а; None — шаблон отсутствует."""
    path = snippets_dir / "openspec" / "config.yaml"
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def schema_sources(snippets_dir: pathlib.Path) -> list[tuple[pathlib.Path, str]]:
    """Файлы схемы: (источник, путь в проекте) без служебных файлов."""
    root = snippets_dir / "openspec" / "schemas" / SCHEMA_NAME
    sources: list[tuple[pathlib.Path, str]] = []
    try:
        files = [path for path in root.rglob("*") if path.is_file()]
    except OSError:
        return []
    for path in sorted(files):
        name = path.name
        if name.startswith("."):
            continue
        rel = path.relative_to(root).as_posix()
        sources.append((path, f"{SCHEMAS_REL}/{rel}"))
    return sources

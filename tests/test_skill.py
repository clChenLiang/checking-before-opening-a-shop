"""Contract tests for the checking-before-opening-a-shop Skill package."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "checking-before-opening-a-shop"
SKILL_FILE = SKILL_ROOT / "SKILL.md"
REFERENCE_DIR = SKILL_ROOT / "references"
SUBTITLE_CORE_INDEX = REFERENCE_DIR / "subtitle-core-index.jsonl"
TITLE_CANDIDATE_INDEX = REFERENCE_DIR / "title-candidate-index.jsonl"

REFERENCE_FILES = (
    "formulas.md",
    "intake-schema.md",
    "pit-taxonomy.md",
    "case-library.md",
    "location-evidence.md",
    "image-and-privacy.md",
    "output-cards.md",
)

DEMO_BVS = (
    "BV1Kw6xBJE1o",
    "BV16nGt61Ezr",
    "BV1zhjV67Exo",
    "BV1waVh6fELh",
    "BV1GkEv6TEjT",
    "BV1gHV26QEkS",
    "BV1yBGJ6wEtN",
    "BV1PL3y6cEbs",
    "BV1QF7b62EfB",
)


def read_required(test: unittest.TestCase, path: Path) -> str:
    """Read a required artifact while reporting absence as an assertion failure."""
    if not path.is_file():
        test.fail(f"required file is missing: {path.relative_to(REPO_ROOT)}")
    return path.read_text(encoding="utf-8")


def parse_simple_frontmatter(test: unittest.TestCase, markdown: str) -> dict[str, str]:
    """Parse the intentionally simple scalar frontmatter without PyYAML."""
    match = re.match(r"\A---\s*\n(.*?)\n---(?:\s*\n|\Z)", markdown, re.DOTALL)
    if match is None:
        test.fail("SKILL.md must begin with YAML frontmatter delimited by ---")

    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        if not separator:
            test.fail(f"frontmatter field is not a key/value scalar: {line!r}")
        key = key.strip()
        if key in fields:
            test.fail(f"frontmatter contains duplicate key: {key}")
        fields[key] = value.strip()
    return fields


def formula_block(test: unittest.TestCase, markdown: str, metric: str) -> str:
    """Return the independent Markdown heading block for one formula metric."""
    headings = list(re.finditer(r"^(#{2,6})\s+(.+?)\s*$", markdown, re.MULTILINE))
    selected = None
    for heading in headings:
        title = re.sub(r"^\d+(?:\.\d+)*[.、:：]?\s*", "", heading.group(2)).strip()
        if re.match(rf"^{re.escape(metric)}(?:\s|[（(]|$)", title):
            selected = heading
            break
    if selected is None:
        test.fail(f"missing independent formula heading for {metric}")

    depth = len(selected.group(1))
    following_heading = re.search(
        rf"^#{{1,{depth}}}\s+",
        markdown[selected.end():],
        re.MULTILINE,
    )
    end = (
        selected.end() + following_heading.start()
        if following_heading is not None
        else len(markdown)
    )
    return markdown[selected.end():end]


class SkillFrontmatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.skill = read_required(self, SKILL_FILE)
        self.frontmatter = parse_simple_frontmatter(self, self.skill)

    def test_frontmatter_has_only_name_and_description(self) -> None:
        self.assertEqual(
            {"name", "description"},
            set(self.frontmatter),
            "SKILL.md frontmatter must contain only name and description",
        )

    def test_name_is_the_published_skill_slug(self) -> None:
        self.assertEqual(
            "checking-before-opening-a-shop",
            self.frontmatter.get("name"),
        )

    def test_description_is_a_plain_string_starting_with_use_when(self) -> None:
        description = self.frontmatter.get("description", "")
        self.assertTrue(description, "description must be a non-empty string")
        self.assertNotIn(description[:1], "[{|>", "description must be a plain scalar string")
        self.assertTrue(
            description.strip("'\"").startswith("Use when"),
            "description must start with 'Use when'",
        )

    def test_description_names_all_trigger_scenarios(self) -> None:
        description = self.frontmatter.get("description", "").lower()
        trigger_groups = {
            "opening a shop": ("open", "opening", "shop", "store", "开店"),
            "break-even": ("break-even", "breakeven", "保本"),
            "location evidence": ("location", "street", "位置", "街道"),
            "image evidence": ("image", "photo", "screenshot", "图片", "照片", "截图"),
            "case matching": ("case", "comparable", "match", "案例", "匹配"),
        }
        for scenario, terms in trigger_groups.items():
            with self.subTest(scenario=scenario):
                self.assertTrue(
                    any(term in description for term in terms),
                    f"description must cover the {scenario} trigger",
                )


class SkillReferenceContractTests(unittest.TestCase):
    def test_all_seven_references_exist_and_are_linked_directly(self) -> None:
        skill = read_required(self, SKILL_FILE)
        missing_files = [name for name in REFERENCE_FILES if not (REFERENCE_DIR / name).is_file()]
        missing_links = [
            name for name in REFERENCE_FILES if f"references/{name}" not in skill
        ]
        self.assertEqual([], missing_files, f"missing reference files: {missing_files}")
        self.assertEqual([], missing_links, f"SKILL.md does not directly link: {missing_links}")

    def test_search_indexes_exist_and_are_linked_directly(self) -> None:
        skill = read_required(self, SKILL_FILE)
        for filename in ("subtitle-core-index.jsonl", "title-candidate-index.jsonl"):
            with self.subTest(filename=filename):
                self.assertTrue((REFERENCE_DIR / filename).is_file())
                self.assertIn(f"references/{filename}", skill)
        self.assertRegex(skill, r"\brg\b")
        self.assertRegex(skill, r"(?:少量|少数).{0,20}(?:候选|结果)")
        self.assertRegex(skill, r"(?:不得|不要|禁止|绝不).{0,30}(?:整份|整个|全量).{0,20}(?:上下文|读入|加载|塞)")

    def test_documented_repo_root_search_really_returns_a_bounded_hit(self) -> None:
        relative_index = Path(
            "skills/checking-before-opening-a-shop/references/title-candidate-index.jsonl"
        )
        if shutil.which("rg"):
            result = subprocess.run(
                ["rg", "-i", "-m", "10", "奶茶", str(relative_index)],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            hits = result.stdout.splitlines()
        else:
            hits = [
                line
                for line in (REPO_ROOT / relative_index).read_text(encoding="utf-8").splitlines()
                if "奶茶" in line
            ][:10]
        self.assertGreater(len(hits), 0)
        self.assertLessEqual(len(hits), 10)
        self.assertTrue(all("奶茶" in line for line in hits))

        skill = read_required(self, SKILL_FILE)
        self.assertIn("skills/checking-before-opening-a-shop/references/title-candidate-index.jsonl", skill)
        self.assertIn("<skill-dir>/references/title-candidate-index.jsonl", skill)
        self.assertRegex(skill, r"(?:-m\s+10|head\s+-n\s+10)")
        self.assertNotIn("references/*-index.jsonl", skill)

    def test_subtitle_core_index_has_exact_provenance_and_compact_fields(self) -> None:
        lines = read_required(self, SUBTITLE_CORE_INDEX).splitlines()
        self.assertEqual(40, len(lines))
        records = [json.loads(line) for line in lines]
        self.assertEqual(40, len({record["bvid"] for record in records}))
        required = {
            "bvid",
            "title",
            "source_mid",
            "source_account",
            "source_account_status",
            "subtitle_sample",
            "tags",
            "evidence_index",
        }
        for record in records:
            with self.subTest(bvid=record.get("bvid")):
                self.assertEqual(required, set(record))
                self.assertRegex(record["bvid"], r"^BV[0-9A-Za-z]{10}$")
                self.assertTrue(record["title"])
                self.assertIn(record["source_mid"], (37938807, 413418229))
                self.assertIn("MID", record["source_account"])
                self.assertEqual("待在线复核", record["source_account_status"])
                self.assertIn(record["subtitle_sample"], ("primary-30", "secondary-10"))
                self.assertIsInstance(record["tags"], list)
                self.assertIsInstance(record["evidence_index"], list)
                for item in record["evidence_index"]:
                    self.assertEqual({"time", "tags", "numbers"}, set(item))
                    self.assertNotIn("text", item)

        primary = [record for record in records if record["subtitle_sample"] == "primary-30"]
        secondary = [record for record in records if record["subtitle_sample"] == "secondary-10"]
        self.assertEqual(30, len(primary))
        self.assertEqual(10, len(secondary))
        primary_hash = hashlib.sha256(
            "\n".join(record["bvid"] for record in primary).encode()
        ).hexdigest()
        secondary_hash = hashlib.sha256(
            "\n".join(record["bvid"] for record in secondary).encode()
        ).hexdigest()
        self.assertEqual("31dc3e8b65b5bbfcf8e73c6f700e810618398161a2ae143c7c131657adec31f3", primary_hash)
        self.assertEqual("93b63d469a539308155c75b2e7556d050070d371429db5990451c30d17907d6a", secondary_hash)

    def test_title_candidate_index_preserves_catalog_count_and_fields(self) -> None:
        lines = read_required(self, TITLE_CANDIDATE_INDEX).splitlines()
        self.assertEqual(667, len(lines))
        records = [json.loads(line) for line in lines]
        self.assertEqual(667, len({record["bvid"] for record in records}))
        required = {"bvid", "title", "category", "risk_flags", "duration"}
        for record in records:
            with self.subTest(bvid=record.get("bvid")):
                self.assertEqual(required, set(record))
                self.assertRegex(record["bvid"], r"^BV[0-9A-Za-z]{10}$")
                self.assertTrue(record["title"])
                self.assertTrue(record["category"])
                self.assertIsInstance(record["risk_flags"], list)
                self.assertIsInstance(record["duration"], int)
                self.assertGreater(record["duration"], 0)

    def test_formula_reference_defines_expressions_and_units(self) -> None:
        text = read_required(self, REFERENCE_DIR / "formulas.md")
        metrics = {
            "贡献毛利": (r"元", r"-|−"),
            "贡献毛利率": (r"%|比例|小数", r"-|−"),
            "固定成本": (r"元/月|元每月", r"\+"),
            "保本月销": (r"元/月|元每月", r"/|÷"),
            "保本日销": (r"元/天|元每天", r"/|÷"),
            "保本订单": (r"单/天|单每天", r"/|÷"),
            "所需有效客流": (r"人/天|人每天|人次/天", r"/|÷"),
            "产能压力": (r"%|比例|小数", r"/|÷"),
            "月经营利润": (r"元/月|元每月", r"-|−"),
            "现金跑道": (r"个月|月", r"/|÷"),
            "静态回本周期": (r"个月|月", r"/|÷"),
        }
        for metric, (unit_pattern, operator_pattern) in metrics.items():
            with self.subTest(metric=metric):
                block = formula_block(self, text, metric)
                metric_pattern = (
                    rf"{re.escape(metric)}(?!率)" if metric == "贡献毛利" else re.escape(metric)
                )
                formula_lines = [
                    line.strip(" `-*\t")
                    for line in block.splitlines()
                    if re.search(rf"{metric_pattern}.{{0,60}}[=＝]", line)
                ]
                self.assertTrue(
                    formula_lines,
                    f"{metric} needs its own single-line equation inside its heading block",
                )
                formula = formula_lines[0]
                right_hand_side = re.split(r"[=＝]", formula, maxsplit=1)[1]
                self.assertRegex(right_hand_side, operator_pattern, f"{metric} must include its operator")
                self.assertRegex(formula, unit_pattern, f"{metric} must define its output unit")

    def test_formula_reference_handles_unknowns_without_inventing_zero(self) -> None:
        text = read_required(self, REFERENCE_DIR / "formulas.md")
        normalized = re.sub(r"\s+", "", text).lower()
        self.assertIn("unknown", normalized)
        self.assertRegex(
            normalized,
            r"unknown.{0,100}(?:不得|不能|不允许|禁止|不直接|不默认|不作为).{0,20}(?:按0|为0|零|代入|计算)",
            "unknown inputs must not silently become zero or enter a precise calculation",
        )

    def test_formula_reference_does_not_double_count_owner_salary(self) -> None:
        text = read_required(self, REFERENCE_DIR / "formulas.md")
        normalized = re.sub(r"\s+", "", text)
        self.assertRegex(
            normalized,
            r"(?:老板工资|店主工资).{0,100}(?:不重复|避免重复|只计一次|只出现一次|不得重复)",
        )

    def test_case_library_contains_nine_structured_demos(self) -> None:
        text = read_required(self, REFERENCE_DIR / "case-library.md")
        heading_pattern = re.compile(
            r"^##\s+Demo\s+([1-9])(?:\s*[:：-]\s*.+?)?\s*$",
            re.MULTILINE | re.IGNORECASE,
        )
        headings = list(heading_pattern.finditer(text))
        self.assertEqual(9, len(headings), "case library must have exactly nine '## Demo N' sections")
        self.assertEqual(list(range(1, 10)), [int(item.group(1)) for item in headings])

        seen_bvs: set[str] = set()
        required_labels = (
            "案例名",
            "关键匹配字段证据",
            "已核验数字",
            "坑位",
            "推荐理由",
            "为什么像",
            "哪里不像",
            "节目搜索词",
        )
        for index, heading in enumerate(headings):
            end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
            block = text[heading.end():end]
            demo_number = int(heading.group(1))
            with self.subTest(demo=demo_number):
                bvs = re.findall(r"BV[0-9A-Za-z]{10}", block)
                self.assertEqual(1, len(bvs), "each Demo must contain exactly one BV")
                self.assertNotIn(bvs[0], seen_bvs, "Demo BV values must be unique")
                seen_bvs.add(bvs[0])
                values: dict[str, str] = {}
                for label in required_labels:
                    field = re.search(
                        rf"^[ \t]*(?:[-*][ \t]*)?(?:\*\*)?{label}(?:(?:\*\*)[ \t]*[:：]|[:：][ \t]*(?:\*\*)?)[ \t]*(\S[^\n]*)$",
                        block,
                        re.MULTILINE,
                    )
                    self.assertIsNotNone(field, f"Demo is missing a same-line value for {label}")
                    values[label] = field.group(1).strip().strip("*` ")
                self.assertEqual(
                    "逐字段见已核验数字，不设整案等级",
                    values["关键匹配字段证据"],
                )
                verified_numbers = values["已核验数字"]
                self.assertRegex(
                    verified_numbers,
                    r"[0-9一二三四五六七八九十百千万亿两]|无公开数字|未披露",
                    "verified numbers must contain a number or an explicit no-public-number marker",
                )
                numeric_claims = [
                    claim
                    for claim in verified_numbers.split("；")
                    if re.search(r"\d", claim) and "未披露" not in claim
                ]
                self.assertTrue(numeric_claims)
                for claim in numeric_claims:
                    self.assertRegex(
                        claim,
                        r"（[ABCD]，\d{2}:\d{2}",
                        "each numeric claim needs its own field grade and timestamp",
                    )
        self.assertEqual(set(DEMO_BVS), seen_bvs)

    def test_demos_name_exact_video_source_and_search_fallback(self) -> None:
        text = read_required(self, REFERENCE_DIR / "case-library.md")
        headings = list(re.finditer(r"^##\s+Demo\s+[1-9].*$", text, re.MULTILINE))
        for index, heading in enumerate(headings):
            end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
            block = text[heading.end():end]
            with self.subTest(demo=index + 1):
                self.assertRegex(block, r"(?m)^\s*视频标题：\S.+$")
                self.assertRegex(block, r"(?m)^\s*来源账号：B站空间 MID (?:37938807|413418229)（待在线复核）$")
                self.assertRegex(block, r"(?m)^\s*节目搜索词：.+BV[0-9A-Za-z]{10}$")

    def test_positive_control_has_independent_admission_gate(self) -> None:
        text = read_required(self, REFERENCE_DIR / "case-library.md")
        normalized = re.sub(r"\s+", "", text)
        self.assertRegex(normalized, r"正向对照.{0,300}coverage.{0,30}(?:>=|\u2265)0\.35")
        self.assertRegex(normalized, r"正向对照.{0,400}关键约束.{0,40}可比")
        self.assertRegex(normalized, r"正向对照.{0,500}(?:强冲突|冲突边界)")
        self.assertRegex(normalized, r"正向对照.{0,600}暂无")

    def test_skill_reuses_user_input_and_allows_empty_case_states(self) -> None:
        skill = read_required(self, SKILL_FILE)
        normalized = re.sub(r"\s+", "", skill)
        self.assertRegex(normalized, r"先抽取.{0,40}用户.{0,40}已有输入")
        self.assertRegex(normalized, r"只问.{0,30}(?:决定性|改变结论).{0,20}(?:缺口|字段|问题)")
        self.assertIn("暂无可靠案例", skill)
        self.assertIn("同坑参考", skill)

    def test_case_library_marks_evidence_and_similarity_boundaries(self) -> None:
        text = read_required(self, REFERENCE_DIR / "case-library.md")
        for grade in ("A", "B", "C", "D"):
            with self.subTest(grade=grade):
                self.assertRegex(
                    text,
                    rf"证据(?:等级|级别)?\s*[:：-]?\s*{grade}\s*级?",
                    f"case library must explicitly label evidence grade {grade}",
                )
        self.assertIn("像", text, "each match needs a visible 'why similar' boundary")
        self.assertIn("不像", text, "each match needs a visible 'why different' boundary")

    def test_location_evidence_separates_fact_inference_and_unknown(self) -> None:
        text = read_required(self, REFERENCE_DIR / "location-evidence.md")
        for evidence_class in ("官方字段", "模型推断", "未知"):
            with self.subTest(evidence_class=evidence_class):
                self.assertIn(evidence_class, text)

    def test_location_evidence_forbids_calling_heat_real_footfall(self) -> None:
        text = read_required(self, REFERENCE_DIR / "location-evidence.md")
        normalized = re.sub(r"\s+", "", text)
        direct_negation = re.search(
            r"(?:热度|热力)(?:值|指标)?(?:不是|不等于|并非)(?:真实|实际)客流",
            normalized,
        )
        explicit_prohibition = re.search(
            r"(?:禁止|不得|不能)(?:把|将)?(?:平台)?(?:热度|热力)(?:值|指标)?(?:称为|视为|当作)(?:真实|实际)客流",
            normalized,
        )
        self.assertTrue(
            direct_negation or explicit_prohibition,
            "must explicitly state that heat is not real footfall or forbid describing it as such",
        )

    def test_image_policy_requires_three_visible_source_labels(self) -> None:
        text = read_required(self, REFERENCE_DIR / "image-and-privacy.md")
        labels = (
            "你上传的现场图",
            "节目截图",
            "AI 情境插画",
        )
        for label in labels:
            with self.subTest(label=label):
                self.assertIn(label, text)
        self.assertRegex(text, r"(?:可见|显示|标注|标签)")

    def test_output_contract_defines_each_named_card(self) -> None:
        text = read_required(self, REFERENCE_DIR / "output-cards.md")
        card_names = (
            "结论和最大数字",
            "人、货、场、钱四道闸",
            "生存账与产能",
            "位置证据",
            "历史案例镜像",
            "行动和节目推荐",
        )
        for number, card_name in enumerate(card_names, start=1):
            with self.subTest(card=number):
                self.assertRegex(
                    text,
                    rf"卡\s*{number}\s*[:：-]\s*{re.escape(card_name)}",
                    f"missing fixed title for card {number}",
                )

    def test_output_contract_defines_rendering_and_layout_fallbacks(self) -> None:
        text = read_required(self, REFERENCE_DIR / "output-cards.md")
        normalized = re.sub(r"\s+", "", text)
        self.assertRegex(text, r"1080\s*[×xX*]\s*1440")
        self.assertRegex(normalized, r"7%.*安全区|安全区.*7%")
        self.assertRegex(normalized, r"(?:直接生成|直接渲染).{0,60}(?:6张|六张).{0,20}卡")
        self.assertRegex(
            normalized,
            r"(?:只能输出文本|文本降级).{0,100}(?:逐卡文案|构图说明|图片提示词)",
        )

    def test_output_contract_has_a_low_confidence_state(self) -> None:
        text = read_required(self, REFERENCE_DIR / "output-cards.md")
        self.assertIn("低置信度", text)

    def test_output_contract_defines_confidence_ceilings(self) -> None:
        text = read_required(self, REFERENCE_DIR / "output-cards.md")
        required_phrases = (
            "财务 Unknown：低",
            "不输出方向性盈利结论",
            "claimed / program_self_report：低",
            "estimated：最高中",
            "observed / contracted",
            "决定字段彼此一致",
            "仅图片、POI 或平台热度且未覆盖营业时段现场采样：最高中",
            "7 天 × 3 时段",
            "同一点位",
            "与计划营业时段吻合",
            "同坑、C/D 级或 coverage < 35%：低",
            "中度匹配：最高中",
            "决定性关键字段均有 A/B 级证据",
            "冲突时取较低",
            "卡 1、卡 3 与文本降级",
        )
        for phrase in required_phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()

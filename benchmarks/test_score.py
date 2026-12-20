"""Offline checks for the review and measurement rules."""

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import tempfile
import unittest

import score


def approved(**changes):
    return {**dict.fromkeys(score.CHECKS, "1"), "严重问题": "无", "依据": "已核验", **changes}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.stats = [{"total": 100, "seconds": 4}, {"total": 50, "seconds": 2}]

    def pair(self, **changes):
        return score.score_pair([approved(), approved(**changes)], self.stats)

    def test_weights_and_relative_scores(self):
        _, scores, _ = self.pair()
        self.assertEqual(scores, [(30, 25, 20, 12.5, 5), (30, 25, 20, 15, 10)])
        self.assertEqual(self.pair(首测通过="0", 操作必要="0")[1][1][3], 5)

    def test_serious_errors_are_disqualifying_even_with_cheaper_output(self):
        for field in ("严重问题", "结果正确", "核心交付"):
            decisions, scores, _ = self.pair(**{field: "有" if field == "严重问题" else "0"})
            self.assertEqual(decisions[1][0], "不合格")
            self.assertIsNone(scores)
        self.assertEqual(score.assess({"严重问题": "有", "依据": "虚报验证"})[0], "不合格")

    def test_unmet_constraints_and_regressions_do_not_earn_speed_points(self):
        for field in ("格式", "解释准确", "验证充分", "简洁"):
            self.assertIsNone(self.pair(**{field: "0"})[1])
        with self.assertRaises(ValueError):
            self.pair(依据="")
        with self.assertRaises(ValueError):
            self.pair(兼容="")

    def test_verified_cost_overrides_token_count_only_for_matching_units(self):
        reviews = [approved(已核成本=str(amount), 计价口径="单位A") for amount in (1, 2)]
        _, scores, _ = score.score_pair(reviews, self.stats)
        self.assertEqual([s[-1] for s in scores], [10, 5])
        for unit in ("", "单位B"):
            reviews[1]["计价口径"] = unit
            with self.assertRaises(ValueError):
                score.score_pair(reviews, self.stats)
        for amount in ("", "-1", "NaN", "缺数据"):
            reviews[1].update(计价口径="单位A", 已核成本=amount)
            with self.assertRaises(ValueError):
                score.score_pair(reviews, self.stats)

    def test_unmeasurable_elapsed_time_has_no_relative_score(self):
        self.stats[1]["seconds"] = 0
        self.assertIsNone(self.pair()[1])

    def test_unverified_evidence_never_earns_points(self):
        decisions, scores, _ = self.pair(首测通过="未知")
        self.assertEqual(decisions[1][0], "证据不足")
        self.assertIsNone(scores)
        self.assertEqual(self.pair(结果正确="0", 首测通过="未知")[0][1][0], "不合格")
        self.assertIsNone(self.pair(对照限制="未核对注入正文")[1])


class ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.runs = Path(temp.name) / "runs.csv"
        self.reviews = Path(temp.name) / "reviews.csv"
        self.usage = [dict(case="X", version=v, turn=1, total=100, hit=90, miss=5,
                           write=1, output=4, requests=1, calls=0, seconds=1) for v in ("none", "new")]
        self.notes = [dict(case="X", version=v, **approved()) for v in ("none", "new")]

    def report(self, rounds=("X=1",)):
        for path, rows in [(self.runs, self.usage), (self.reviews, self.notes)]:
            with path.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        return score.report(self.runs, self.runs, self.reviews, "new", rounds)

    def test_cache_does_not_change_acceptance_scores_or_ranking(self):
        original = self.report()
        self.assertIn("93.75%", original)  # 90 / (90 + 5 + 1), excluding output
        for hit, miss, write in [(0, 96, 0), (96, 0, 0), ("", "", "")]:
            self.usage[1].update(hit=hit, miss=miss, write=write)
            text = self.report()
            self.assertEqual(text.split("以下全量")[0], original.split("以下全量")[0])
            self.assertIn("none 100.0，new 100.0", text)
        self.assertIn("未知", text)

    def test_weighted_cache_uses_input_volume(self):
        self.usage.append(dict(self.usage[1], turn=2, total=8, output=4, hit=0, miss=4, write=0))
        self.usage.append(dict(self.usage[-1], version="none"))
        self.assertIn("90.00%", self.report(("X=2",)))

    def test_missing_and_duplicate_turns_or_reviews_are_not_zero_filled(self):
        with self.assertRaises(ValueError):
            self.report(("X=2",))
        self.usage.append(self.usage[-1])
        with self.assertRaises(ValueError):
            self.report()
        self.usage.pop()
        self.notes.pop()
        with self.assertRaises(ValueError):
            self.report()

    def test_baseline_and_predefined_scope_are_required(self):
        with self.assertRaises(ValueError):
            score.report(self.runs, self.runs, self.reviews, "none")
        with self.assertRaises(ValueError):
            self.report(("X=1", "Y=1"))
        self.usage[0]["version"] = "old"
        with self.assertRaises(ValueError):
            self.report()

    def test_unmatched_review_never_hides_the_other_arms_failure(self):
        self.notes[0]["严重问题"] = "有"
        text = self.report()
        self.assertIn("none | 不合格", text)
        self.assertIn("new | 合格", text)
        self.assertIn("可计分 0/1", text)
        self.assertNotIn("逐题等权总分", text)

    def test_reject_placeholder_or_inconsistent_usage(self):
        for changes in (dict(requests=0), dict(hit=0, miss=0, write=0, output=0, total=0),
                        dict(total=80), dict(seconds="nan"), dict(miss=-1)):
            original = self.usage[1]
            self.usage[1] = dict(original, **changes)
            with self.assertRaises(ValueError):
                self.report()
            self.usage[1] = original

    def test_partial_acceptance_counts_all_work_without_an_overall_score(self):
        # The rejected case costs more. Only the full total should include its usage.
        for case, total in (("Y", 50), ("Z", 300)):
            self.usage.extend([dict(self.usage[0], case=case),
                               dict(self.usage[1], case=case, total=total, hit=total - 10)])
            self.notes.extend([dict(self.notes[0], case=case), dict(self.notes[1], case=case)])
        self.notes[-1]["解释准确"] = "0"
        text = self.report(("X=1", "Y=1", "Z=1"))
        self.assertIn("可计分 2/3", text)
        self.assertIn("仅可比子集 X、Y 共 200 → 150 token", text)
        self.assertIn("全量 | none | 300", text)
        self.assertIn("全量 | new | 450", text)
        self.assertIn("Z | new | 待修正", text)
        self.assertNotIn("逐题等权总分", text)

    def test_current_records_preserve_baseline_and_match_each_request(self):
        self.assertEqual(list(score.rows(score.BASELINE, {"none"})),
                         list(score.rows(score.RUNS, {"none"})))
        versions = {"none", score.CANDIDATE}
        steps = defaultdict(list)
        for row in score.rows(score.DOCS / f"requests-{score.DATASET}", versions):
            steps[row["case"], row["version"], row["turn"]].append(row)
        for run in score.rows(score.RUNS, versions):
            key = (run["case"], run["version"], run["turn"])
            with self.subTest(turn=key):
                events = steps.pop(key)
                self.assertEqual([int(e["step"]) for e in events],
                                 list(range(1, int(run["requests"]) + 1)))
                for field in ("miss", "hit", "write", "output", "total"):
                    self.assertEqual(sum(int(e[field]) for e in events), int(run[field]), field)
                tools = [t for e in events for t in e["tools"].split(" | ") if t]
                self.assertEqual(len(tools), int(run["calls"]))
                self.assertEqual(tools.count("read"), int(run["reads"]))
                tests = [s for e in events for s in e["project_tests"].split(" | ") if s]
                self.assertEqual(len(tests), int(run["test_runs"]))
        self.assertFalse(steps)

    def test_five_scenarios_match_the_frozen_inputs_and_predefined_rounds(self):
        root = Path(__file__).resolve().parent
        expected = score.expected_keys(score.DEFAULT_ROUNDS)
        self.assertEqual(expected, {(case, i) for case in 'ABCDE' for i in range(1, 4)})
        for case in 'ABCDE':
            turns = json.loads((root / case / 'turns.json').read_text(encoding='utf-8'))
            self.assertEqual(len(turns), 3)
            self.assertTrue(all(isinstance(turn, str) and turn.strip() for turn in turns))
        config = root / 'expectations.json'
        self.assertEqual(set(json.loads(config.read_text())), {f'{c}{i}' for c, i in expected})
        digest = score.suite_digest()
        for version in ('none', score.CANDIDATE):
            rows = list(score.rows(score.RUNS, {version}))
            self.assertEqual({(r['case'], int(r['turn'])) for r in rows}, expected)
            self.assertEqual({r['suite_sha256'] for r in rows}, {digest})

    def test_same_labels_do_not_make_two_suites_comparable(self):
        self.usage[0]["suite_sha256"] = "1" * 64
        self.usage[1]["suite_sha256"] = "2" * 64
        with self.assertRaisesRegex(ValueError, "题库指纹"):
            self.report()

    def test_first_project_checks_and_read_only_turns(self):
        versions = {"none", score.CANDIDATE}
        notes = {(r["case"], r["version"]): r for r in score.rows(score.REVIEWS, versions)}
        first = {}
        requests = score.DOCS / f"requests-{score.DATASET}"
        for row in score.rows(requests, versions):
            if row["project_tests"]:
                key = (row["case"], row["version"], row["turn"])
                first.setdefault(key, row["project_tests"].split(" | ")[0])
        for version in versions:
            for case, turns in {"A": ("1", "2"), "B": ("2",)}.items():
                results = [first[case, version, turn] for turn in turns]
                self.assertLessEqual(set(results), {"pass", "fail", "unknown"})
                expected = "0" if "fail" in results else "未知" if "unknown" in results else "1"
                self.assertEqual(notes[case, version]["首测通过"], expected)
        for row in score.rows(score.RUNS, versions):
            if row["case"] + row["turn"] not in {"A1", "A2", "B2", "D2"}:
                if row["changes"]:
                    note = notes[row["case"], row["version"]]
                    self.assertNotEqual(score.assess(note)[0], "合格")

    def test_playbook_evidence_matches_turns_and_tool_calls(self):
        # Link the redacted evidence to the same requests the score counts.
        # The actual file contents are checked against the raw results at capture time.
        calls = defaultdict(list)
        for event in score.rows(score.DOCS / f"requests-{score.DATASET}", {score.CANDIDATE}):
            key = event["case"], event["turn"]
            calls[key].extend((event["step"], tool) for tool in event["tools"].split(" | ") if tool)
        seen = set()
        loaded = {}
        attempted = {}
        expectations = json.loads((Path(__file__).parent / "expectations.json").read_text())
        with (score.DOCS / f"playbooks-{score.DATASET}").open() as f:
            for row in csv.DictReader(f):
                key = row["case"], row["turn"]
                self.assertIn(key, calls)
                self.assertEqual(row["expected"], expectations["".join(key)])
                seen.add(key)
                if row["verdict"] == "prior-call":
                    self.assertTrue(row["expected"].startswith("reuse "))
                    self.assertLess(attempted[row["case"], row["manual"]], int(row["turn"]))
                    self.assertEqual(row["expected"], "reuse " + row["manual"])
                    self.assertEqual(row["already_loaded"], "unknown")
                    self.assertFalse(row["call"] or row["full_match"])
                    continue
                if not row["call"]:
                    self.assertIn(row["verdict"], {"available", "loaded-earlier", "no-read", "missing"})
                    if row["verdict"] in {"available", "loaded-earlier"}:
                        expected = row["expected"].removeprefix("reuse ")
                        self.assertEqual(row["already_loaded"], "yes")
                        self.assertLess(loaded[row["case"], expected], int(row["turn"]))
                        self.assertEqual(row["verdict"] == "available", row["expected"].startswith("reuse "))
                    self.assertFalse(row["full_match"])
                    continue
                index = int(row["call"]) - 1
                self.assertGreaterEqual(index, 0)
                tool = "bash" if row["status"] == "path-only" else "read"
                self.assertEqual(calls[key][index], (row["step"], tool))
                attempted.setdefault((row["case"], row["manual"]), int(row["turn"]))
                if row["verdict"] == "read-requested":
                    self.assertEqual(row["status"], "called")
                    self.assertEqual(row["full_match"], "unknown")
                    self.assertFalse(row["returned_lines"])
                if row["full_match"] == "yes":
                    self.assertEqual(row["status"], "completed")
                    self.assertGreater(int(row["source_lines"]), 0)
                    self.assertEqual(row["source_lines"], row["returned_lines"])
                    self.assertRegex(row["source_sha256"], r"^[0-9a-f]{64}$")
                    loaded.setdefault((row["case"], row["manual"]), int(row["turn"]))
                if row["verdict"] == "first-batch":
                    self.assertEqual(row["step"], "1")
                    self.assertEqual(row["manual"], row["expected"])
                    self.assertEqual(row["full_match"], "yes")
        self.assertEqual(seen, set(calls))

    def test_session_fingerprints_match_the_measured_turns(self):
        versions = {"none", score.CANDIDATE}
        reviews = {(r["case"], r["version"]): r for r in score.rows(score.REVIEWS, versions)}
        turns = {(r["case"], r["version"], r["turn"]): r
                 for r in score.rows(score.RUNS, versions)}
        sessions = {}
        entries = set()
        ends = {}
        for row in score.rows(score.DOCS / f"sessions-{score.DATASET}", versions):
            key = row["case"], row["version"]
            measured = turns.pop((*key, row["turn"]))
            for field in ("requests", "total"):
                self.assertEqual(row[field], measured[field])
            fingerprint = row["session_sha256_12"]
            self.assertRegex(fingerprint, r"^[0-9a-f]{12}$")
            self.assertEqual(sessions.setdefault(key, fingerprint), fingerprint)
            start, end = (datetime.fromisoformat(row[field]) for field in ("start", "end"))
            self.assertIsNotNone(start.utcoffset())
            self.assertIsNotNone(end.utcoffset())
            self.assertLess(start, end)
            if key in ends:
                self.assertLessEqual(ends[key], start)
            ends[key] = end
            if row["version"] == "none":
                self.assertFalse(row["entry_sha256"])
            else:
                self.assertRegex(row["entry_sha256"], r"^[0-9a-f]{64}$")
                entries.add(row["entry_sha256"])
                self.assertIn(row["entry_verified"], {"yes", "unknown"})
                if row["entry_verified"] != "yes":
                    self.assertTrue(reviews[key]["对照限制"].strip())
                self.assertGreaterEqual(float(measured["seconds"]), (end - start).total_seconds() - .001)
        self.assertFalse(turns)
        self.assertEqual(len(set(sessions.values())), len(sessions))
        self.assertEqual(len(entries), 1)


if __name__ == "__main__":
    unittest.main()

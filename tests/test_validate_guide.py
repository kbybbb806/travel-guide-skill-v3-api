import copy
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_guide import validate_plan  # noqa: E402


class ValidateGuideTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((ROOT / "tests" / "fixtures" / "valid-plan.json").read_text(encoding="utf-8"))

    def test_valid_plan_has_no_errors(self):
        self.assertEqual([], validate_plan(self.plan))

    def test_day_count_must_match_days(self):
        plan = copy.deepcopy(self.plan)
        plan["trip"]["dayCount"] = 2
        self.assertTrue(any("dayCount" in error for error in validate_plan(plan)))

    def test_every_day_must_include_three_meals(self):
        plan = copy.deepcopy(self.plan)
        del plan["days"][0]["mealPlan"]["dinner"]
        self.assertTrue(any("dinner" in error for error in validate_plan(plan)))

    def test_source_references_must_exist(self):
        plan = copy.deepcopy(self.plan)
        plan["places"][0]["sourceRefs"] = ["missing-source"]
        self.assertTrue(any("missing-source" in error for error in validate_plan(plan)))

    def test_verified_route_endpoints_must_be_near_places(self):
        plan = copy.deepcopy(self.plan)
        plan["days"][0]["routes"][0]["path"][0] = {"lat": 35.0, "lng": 119.0}
        self.assertTrue(any("起点" in error for error in validate_plan(plan)))

    def test_mapped_places_require_gcj02_and_tencent_verification(self):
        plan = copy.deepcopy(self.plan)
        plan["places"][1]["coordinate"]["coordSystem"] = "WGS84"
        plan["places"][1]["verification"]["detail"] = False
        errors = validate_plan(plan)
        self.assertTrue(any("GCJ-02" in error for error in errors))
        self.assertTrue(any("detail" in error for error in errors))


if __name__ == "__main__":
    unittest.main()

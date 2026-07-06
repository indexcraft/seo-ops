import os
import textwrap
import unittest

from seo_ops.core.config import load_config
import seo_ops.tasks  # noqa: F401
from seo_ops.core.task_base import TASK_REGISTRY, get_task


class TestConfigLoading(unittest.TestCase):
    def setUp(self):
        self.tmp_path = "/tmp/seo_ops_test_config.yaml"
        os.environ["TEST_SLACK_URL"] = "https://hooks.slack.com/test"
        with open(self.tmp_path, "w") as f:
            f.write(textwrap.dedent("""
                global:
                  timezone: "Asia/Kolkata"
                  output_dir: "./reports"
                  slack_webhook_url: "${TEST_SLACK_URL}"
                  claude_api_key: ""
                  claude_model: "claude-sonnet-4-6"
                jobs:
                  - name: test_job
                    task: indexation_check
                    schedule: "0 9 * * MON"
                    notify: ["file"]
                    params:
                      site_url: "https://example.com"
                      urls: ["https://example.com/a"]
            """))

    def tearDown(self):
        os.remove(self.tmp_path)

    def test_env_var_resolution(self):
        config = load_config(self.tmp_path)
        self.assertEqual(config.slack_webhook_url, "https://hooks.slack.com/test")

    def test_job_parsed(self):
        config = load_config(self.tmp_path)
        self.assertEqual(len(config.jobs), 1)
        self.assertEqual(config.jobs[0].task, "indexation_check")
        self.assertEqual(config.jobs[0].params["site_url"], "https://example.com")


class TestTaskRegistry(unittest.TestCase):
    def test_all_builtin_tasks_registered(self):
        expected = {
            "indexation_check",
            "structured_data_audit",
            "content_decay_scan",
            "rank_volatility",
            "ai_citation_check",
        }
        self.assertTrue(expected.issubset(set(TASK_REGISTRY.keys())))

    def test_get_task_returns_instance(self):
        task = get_task("indexation_check")
        self.assertEqual(task.name, "indexation_check")

    def test_unknown_task_raises(self):
        with self.assertRaises(ValueError):
            get_task("does_not_exist")


if __name__ == "__main__":
    unittest.main()

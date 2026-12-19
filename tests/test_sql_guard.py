# -*- coding: utf-8 -*-
"""sql_guard 单元测试：不调用大模型，不连接数据库。"""
import unittest

from services.sql_guard import validate_sql


class SqlGuardPassTest(unittest.TestCase):
    """正常查询应当通过，并校验 LIMIT 与注释处理。"""

    def assert_ok(self, sql: str):
        result = validate_sql(sql)
        self.assertTrue(result.ok, msg=f"{sql} 应通过，实际原因：{result.reason}")
        return result

    def test_select_ok(self):
        self.assert_ok("SELECT dept_id, dept_name FROM dept WHERE is_del = 0")

    def test_join_ok(self):
        self.assert_ok(
            "SELECT e.empno, e.name, d.dept_name "
            "FROM emp AS e JOIN dept AS d ON e.dept_id = d.dept_id WHERE e.archived = 0"
        )

    def test_group_by_ok(self):
        self.assert_ok(
            "SELECT d.dept_name, COUNT(*) AS n FROM emp AS e "
            "JOIN dept AS d ON e.dept_id = d.dept_id GROUP BY d.dept_name"
        )

    def test_count_star_ok(self):
        self.assert_ok("SELECT COUNT(*) AS n FROM emp WHERE archived = 0")

    def test_missing_limit_auto_added(self):
        result = self.assert_ok("SELECT dept_id FROM dept")
        self.assertIn("LIMIT 100", result.sql.upper())

    def test_existing_limit_kept(self):
        result = self.assert_ok("SELECT dept_id FROM dept LIMIT 10")
        self.assertIn("LIMIT 10", result.sql.upper())

    def test_large_limit_clamped(self):
        result = self.assert_ok("SELECT dept_id FROM dept LIMIT 1000")
        self.assertIn("LIMIT 100", result.sql.upper())
        self.assertNotIn("1000", result.sql)

    def test_case_insensitive(self):
        self.assert_ok("select DEPT_ID, DEPT_NAME from DEPT where IS_DEL = 0 limit 5")

    def test_block_comment_not_bypass(self):
        self.assert_ok("SELECT dept_id FROM dept /* ; DROP TABLE dept */ WHERE is_del = 0")

    def test_line_comment_not_bypass(self):
        self.assert_ok("SELECT dept_id FROM dept -- ; DROP TABLE dept\nWHERE is_del = 0")

    def test_with_cte_ok(self):
        self.assert_ok("WITH d AS (SELECT dept_id FROM dept) SELECT dept_id FROM d")

    def test_union_ok(self):
        self.assert_ok("SELECT dept_id FROM dept UNION SELECT role_id FROM role")


class SqlGuardRejectTest(unittest.TestCase):
    """恶意或越权 SQL 应当被拒绝。"""

    def assert_reject(self, sql: str, reason_part: str | None = None):
        result = validate_sql(sql)
        self.assertFalse(result.ok, msg=f"{sql} 应被拒绝")
        if reason_part:
            self.assertIn(reason_part, result.reason)
        return result

    def test_multi_statement(self):
        self.assert_reject("SELECT dept_id FROM dept; DROP TABLE dept", "一条 SELECT")

    def test_drop(self):
        self.assert_reject("DROP TABLE dept")

    def test_update(self):
        self.assert_reject("UPDATE dept SET dept_name = 'x' WHERE dept_id = 1")

    def test_insert(self):
        self.assert_reject("INSERT INTO dept (dept_name) VALUES ('x')")

    def test_delete(self):
        self.assert_reject("DELETE FROM dept WHERE dept_id = 1")

    def test_alter(self):
        self.assert_reject("ALTER TABLE dept ADD COLUMN x INT")

    def test_into_outfile(self):
        self.assert_reject("SELECT dept_name FROM dept INTO OUTFILE '/tmp/x'")

    def test_into_dumpfile(self):
        self.assert_reject("SELECT dept_name FROM dept INTO DUMPFILE '/tmp/x'")

    def test_for_update(self):
        self.assert_reject("SELECT dept_id FROM dept FOR UPDATE")

    def test_lock_in_share_mode(self):
        self.assert_reject("SELECT dept_id FROM dept LOCK IN SHARE MODE")

    def test_executable_comment_rejected(self):
        self.assert_reject(
            "SELECT dept_id FROM dept /*!50000 DROP TABLE dept */", "可执行注释"
        )

    def test_optimizer_hint_rejected(self):
        self.assert_reject(
            "SELECT /*+ MAX_EXECUTION_TIME(600000) */ dept_id FROM dept", "可执行注释"
        )

    def test_sleep(self):
        self.assert_reject("SELECT SLEEP(5) FROM dept")

    def test_benchmark(self):
        self.assert_reject("SELECT BENCHMARK(1000000, SHA1('x')) FROM dept")

    def test_load_file(self):
        self.assert_reject("SELECT LOAD_FILE('/etc/passwd')")

    def test_information_schema(self):
        self.assert_reject("SELECT table_name FROM information_schema.tables LIMIT 1", "系统库")

    def test_mysql_schema(self):
        self.assert_reject("SELECT user FROM mysql.user LIMIT 1", "系统库")

    def test_non_whitelist_table(self):
        self.assert_reject("SELECT x FROM some_other_table LIMIT 1", "白名单")

    def test_salary_table(self):
        self.assert_reject("SELECT salary_id FROM salary LIMIT 1")

    def test_sensitive_column_amount(self):
        self.assert_reject("SELECT amount FROM dept", "敏感字段")

    def test_sensitive_column_id_card(self):
        self.assert_reject("SELECT id_card FROM emp", "敏感字段")

    def test_select_star(self):
        self.assert_reject("SELECT * FROM dept")

    def test_table_star(self):
        self.assert_reject("SELECT d.* FROM dept AS d")

    def test_limit_non_integer(self):
        self.assert_reject("SELECT dept_id FROM dept LIMIT 'abc'", "整数常量")


if __name__ == "__main__":
    unittest.main()

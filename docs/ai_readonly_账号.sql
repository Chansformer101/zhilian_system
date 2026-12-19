-- 自然语言查询专用只读账号。
-- 密码请替换占位符后再执行；不要把真实密码写入代码、文档或日志。
-- 只授予白名单表的 SELECT：dept、role、emp、attendance。
-- 不授予 salary，也不授予 information_schema / mysql / performance_schema / sys。

CREATE USER IF NOT EXISTS 'ai_readonly'@'localhost' IDENTIFIED BY 'PLEASE_REPLACE_PASSWORD';
CREATE USER IF NOT EXISTS 'ai_readonly'@'127.0.0.1' IDENTIFIED BY 'PLEASE_REPLACE_PASSWORD';

REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'ai_readonly'@'localhost';
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'ai_readonly'@'127.0.0.1';

GRANT SELECT ON zhilian.dept TO 'ai_readonly'@'localhost';
GRANT SELECT ON zhilian.role TO 'ai_readonly'@'localhost';
GRANT SELECT ON zhilian.emp TO 'ai_readonly'@'localhost';
GRANT SELECT ON zhilian.attendance TO 'ai_readonly'@'localhost';

GRANT SELECT ON zhilian.dept TO 'ai_readonly'@'127.0.0.1';
GRANT SELECT ON zhilian.role TO 'ai_readonly'@'127.0.0.1';
GRANT SELECT ON zhilian.emp TO 'ai_readonly'@'127.0.0.1';
GRANT SELECT ON zhilian.attendance TO 'ai_readonly'@'127.0.0.1';

FLUSH PRIVILEGES;

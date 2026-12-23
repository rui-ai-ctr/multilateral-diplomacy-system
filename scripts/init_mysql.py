"""初始化本机 MySQL：执行 db/init.sql 与 db/seed.sql，并把连接信息写入项目根目录 .env。

运行：双击 init_mysql.bat，或  backend\\.venv\\Scripts\\python scripts\\init_mysql.py
"""
import argparse
import getpass
import re
import sys
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "diplomacy_db"


def split_statements(script: str):
    """按 DELIMITER 拆分语句，规则与 mysql 命令行一致。"""
    delimiter, buffer = ";", []
    for line in script.splitlines():
        if line.lstrip().startswith("--"):
            continue
        if line.upper().startswith("DELIMITER "):
            delimiter = line.split()[1]
            continue
        buffer.append(line)
        if line.rstrip().endswith(delimiter):
            statement = "\n".join(buffer).strip()[: -len(delimiter)].strip()
            buffer = []
            if statement:
                yield statement


def run_script(connection, path: Path) -> None:
    with connection.cursor() as cursor:
        for statement in split_statements(path.read_text(encoding="utf-8")):
            cursor.execute(statement)
            while cursor.nextset():
                pass
    connection.commit()


def write_env(args, password: str) -> None:
    path = ROOT / ".env"
    kept = []
    if path.exists():
        kept = [line for line in path.read_text(encoding="utf-8").splitlines() if not re.match(r"\s*(MYSQL_|DATABASE_URL)", line)]
    quoted = "'" + password.replace("\\", "\\\\").replace("'", "\\'") + "'"
    lines = [f"MYSQL_HOST={args.host}", f"MYSQL_PORT={args.port}", f"MYSQL_USER={args.user}", f"MYSQL_PASSWORD={quoted}", f"MYSQL_DATABASE={DATABASE}"]
    path.write_text("\n".join([*kept, *lines]) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="初始化多边外交系统数据库")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--user", default="root")
    parser.add_argument("--yes", action="store_true", help="数据库已存在时不再询问，直接重建")
    args = parser.parse_args()
    password = getpass.getpass(f"请输入 MySQL 用户 {args.user} 的密码（输入时不显示）：")

    try:
        connection = pymysql.connect(host=args.host, port=args.port, user=args.user, password=password, charset="utf8mb4")
    except pymysql.err.OperationalError as exc:
        print(f"连接失败：{exc.args[1]}\n请确认 MySQL 服务已启动、端口与密码正确。")
        return 1

    with connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT VERSION()")
            version = cursor.fetchone()[0]
            if int(version.split(".")[0]) < 8:
                print(f"当前版本 {version} 过低，需要 MySQL 8.0 及以上。")
                return 1
            cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = %s", (DATABASE,))
            if cursor.fetchone()[0] and not args.yes:
                if input(f"数据库 {DATABASE} 已存在，继续将清空并重建。输入 yes 确认：").strip().lower() != "yes":
                    print("已取消，未做任何修改。")
                    return 0
        for name in ("init.sql", "seed.sql"):
            print(f"正在执行 db/{name} ...")
            run_script(connection, ROOT / "db" / name)
        with connection.cursor() as cursor:
            cursor.execute("SELECT (SELECT COUNT(*) FROM conferences), (SELECT COUNT(*) FROM outcome_docs), (SELECT COUNT(*) FROM action_items)")
            print("完成：MySQL {}，{} 场会议、{} 份成果文件、{} 项落实行动。".format(version, *cursor.fetchone()))
    write_env(args, password)
    print("连接信息已写入 .env，现在可以运行 start.bat。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

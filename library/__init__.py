"""MySQL 驱动入口

优先使用 mysqlclient（Django 官方要求 2.x）；没装时回退 PyMySQL。
PyMySQL 默认把自己伪装成 MySQLdb 1.4.6，会让 Django 直接拒绝启动，
因此回退前把版本号改成 Django 认可的值。
"""

try:  # 首选：mysqlclient（C 扩展，性能更好）
    import MySQLdb  # noqa: F401
except ImportError:  # 兜底：PyMySQL
    import pymysql

    pymysql.version_info = (2, 2, 1, "final", 0)
    pymysql.__version__ = "2.2.1"
    pymysql.install_as_MySQLdb()
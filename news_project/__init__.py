"""Project package initializer; registers PyMySQL as the MySQL DB-API driver."""

import pymysql

pymysql.install_as_MySQLdb()

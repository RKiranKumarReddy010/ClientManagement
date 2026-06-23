import sys
import os
import time
import json
import logging
import mysql.connector

class DBConnection:
    def __init__(self, host, user, password, database):
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.connection = mysql.connector.connect(
            host=self.host,
            user=self.user,
            password=self.password,         
            database=self.database
        )
        self.cursor = self.connection.cursor()

    def ADDClient(self, query, params=None):
        self.cursor.execute(query, params)
        self.connection.commit()

    def VIEWClients(self, query, params=None):
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    def UPDATEClient(self, query, params=None):
        self.cursor.execute(query, params)
        self.connection.commit()

    def DELETEClient(self, query, params=None):
        self.cursor.execute(query, params)
        self.connection.commit()

    
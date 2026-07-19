import psycopg2
import json
from psycopg2 import sql, extras
from app.core.config import settings

class PostgresHandler:
    """
    A simple PostgreSQL handler using raw SQL.
    Supports connection, query execution, fetching results, and transaction handling.
    """

    def __init__(self):
        self.host = settings.POSTGRESS_HOST
        self.port = settings.POSTGRESS_PORT
        self.database = settings.POSTGRESS_DB
        self.user = settings.POSTGRESS_USER
        self.password = settings.POSTGRESS_PASSWORD
        self.conn = None
        self.cursor = None

        self.connect()

    def connect(self):
        """Establish connection to PostgreSQL"""
        try:
            self.conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
            # Use DictCursor for fetching results as dict
            self.cursor = self.conn.cursor(cursor_factory=extras.DictCursor)
            print("PostgreSQL connection established.")
        except Exception as e:
            print("Error connecting to PostgreSQL:", e)
            raise

    def row_to_dict(self, cursor, row):
        return {desc[0]: value for desc, value in zip(cursor.description, row)}

    def fetch_query(self, query, params=None):
        """
        Execute a SQL query (SELECT)
        """
        if not self.conn:
            self.connect()
        try:
            self.cursor.execute(query, params)
            return [self.row_to_dict(self.cursor, row) for row in self.cursor.fetchall()]
        except Exception as e:
            print("Error executing query:", e)
            if self.conn:
                self.conn.rollback()
            return None
        
    def execute_query(self, query, params=None):
        """
        Execute a SQL query (SELECT, INSERT, UPDATE, DELETE)
        """
        if not self.conn:
            self.connect()
        try:
            self.cursor.execute(query, params)
            
            # If SELECT, fetch results
            if query.strip().lower().startswith("select") or query.strip().lower().startswith("with"):
                return [self.row_to_dict(self.cursor, row) for row in self.cursor.fetchall()]
            else:
                # For INSERT/UPDATE/DELETE
                self.conn.commit()
                return self.cursor.rowcount
        except Exception as e:
            print("Error executing query:", e)
            if self.conn:
                self.conn.rollback()
            return None

    def execute_many(self, query, param_list):
        """
        Execute a query multiple times with different parameters (bulk insert/update)
        """
        if not self.conn:
            self.connect()
        try:
            self.cursor.executemany(query, param_list)
            self.conn.commit()
            return self.cursor.rowcount
        except Exception as e:
            print("Error executing multiple queries:", e)
            if self.conn:
                self.conn.rollback()
            raise

    def get_db_schema(self):
        schema = settings.POSTGRESS_SCHEMA
        limit = 1
        if not self.conn:
            self.connect()
        try:
            tables = self.execute_query(f"SELECT table_name FROM information_schema.tables WHERE table_schema = '{schema}' AND table_type='BASE TABLE';")
            result = {}
            if tables:
                for table in tables:
                    table_name = table["table_name"]
                    columns = self.execute_query(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = '{schema}' AND table_name = '{table_name}';")
                    indexes = self.execute_query(f"SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = '{schema}' AND tablename = '{table_name}';")
                    indexed_columns = []
                    if indexes:
                        for index in indexes:
                            try:
                                col = index["indexdef"].split("(")[1].split(")")[0]
                                indexed_columns.append(col)
                            except: pass
                    
                    pks = self.execute_query(f"SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) WHERE i.indrelid = '{schema}.{table_name}'::regclass AND i.indisprimary;")
                    pk_columns = [pk["attname"] for pk in pks] if pks else []
                    
                    row_count_res = self.execute_query(f'SELECT COUNT(*) AS count FROM "{schema}"."{table_name}"')
                    row_count = row_count_res[0]["count"] if row_count_res else 0
                    sample_rows = self.execute_query(f'SELECT * FROM "{schema}"."{table_name}" LIMIT {limit};')

                    result[table_name] = {
                        "columns": columns,
                        "sample_rows": sample_rows,
                        "indexes": indexed_columns,
                        "pks": pk_columns,
                        "row_count": row_count
                    }
            return result
        except Exception as e:
            print("Error fetching schema:", e)
            return {}

    def close(self):
        """Close cursor and connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("PostgreSQL connection closed.")

"""
数据迁移脚本：将SQLite的book.db迁移到MongoDB
"""
import os
import sqlite3
import logging
from pymongo import MongoClient
import json

logging.basicConfig(level=logging.INFO)


def migrate_book_data():
    """迁移图书数据从SQLite到MongoDB"""
    # 连接SQLite
    parent_path = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    book_db_path = os.path.join(parent_path, "fe", "data", "book.db")
    
    if not os.path.exists(book_db_path):
        logging.warning(f"Book database not found at {book_db_path}")
        return False
    
    sqlite_conn = sqlite3.connect(book_db_path)
    sqlite_cursor = sqlite_conn.cursor()
    
    # 连接MongoDB
    mongo_client = MongoClient('mongodb://localhost:27017/')
    mongo_db = mongo_client['bookstore']
    book_collection = mongo_db['book']
    
    try:
        # 检查是否已经迁移过
        if book_collection.count_documents({}) > 0:
            logging.info("Book data already migrated, skipping...")
            return True
        
        # 检查SQLite表是否存在
        sqlite_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='book'")
        table_exists = sqlite_cursor.fetchone()
        if not table_exists:
            logging.warning("Book table does not exist in SQLite database, skipping migration...")
            return False
        
        # 读取SQLite数据
        sqlite_cursor.execute("SELECT * FROM book")
        rows = sqlite_cursor.fetchall()
        
        # 获取列名
        columns = [description[0] for description in sqlite_cursor.description]
        
        # 插入MongoDB
        books = []
        for row in rows:
            book_doc = {}
            for i, col in enumerate(columns):
                value = row[i]
                # 处理BLOB类型（picture字段）
                if col == "picture" and value:
                    # 将BLOB转换为base64字符串
                    import base64
                    value = base64.b64encode(value).decode('utf-8')
                # 处理TEXT类型的tags
                elif col == "tags" and value:
                    # tags在SQLite中是换行分隔的字符串，转换为列表
                    if isinstance(value, str):
                        value = [tag.strip() for tag in value.split('\n') if tag.strip()]
                book_doc[col] = value
            books.append(book_doc)
        
        # 批量插入
        if books:
            book_collection.insert_many(books)
            logging.info(f"Migrated {len(books)} books to MongoDB")
        
        return True
        
    except Exception as e:
        logging.error(f"Migration error: {e}")
        return False
    finally:
        sqlite_conn.close()
        mongo_client.close()


if __name__ == "__main__":
    migrate_book_data()


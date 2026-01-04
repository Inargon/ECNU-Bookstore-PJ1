import logging
import os
import pymongo
from pymongo import MongoClient
import threading
import time


class Store:
    client: MongoClient
    db: pymongo.database.Database

    def __init__(self, db_path):
        # 连接到本地MongoDB
        self.client = MongoClient('mongodb://localhost:27017/')
        self.db = self.client['bookstore']
        self.init_collections()
        self.init_collections()

    def init_collections(self):
        try:
            # 创建集合（如果不存在）
            collections = ['user', 'user_store', 'store', 'new_order', 'new_order_detail', 'book']
            
            for collection_name in collections:
                if collection_name not in self.db.list_collection_names():
                    self.db.create_collection(collection_name)
            
            # 创建索引以优化查询性能
            # user集合索引
            self.db.user.create_index("user_id", unique=True)
            self.db.user.create_index("token")
            
            # user_store集合索引
            self.db.user_store.create_index([("user_id", 1), ("store_id", 1)], unique=True)
            self.db.user_store.create_index("store_id")
            
            # store集合索引
            self.db.store.create_index([("store_id", 1), ("book_id", 1)], unique=True)
            self.db.store.create_index("store_id")
            self.db.store.create_index("book_id")
            
            # new_order集合索引
            self.db.new_order.create_index("order_id", unique=True)
            self.db.new_order.create_index("user_id")
            self.db.new_order.create_index("store_id")
            self.db.new_order.create_index("status")  # 订单状态索引
            self.db.new_order.create_index("create_time")  # 创建时间索引，用于超时取消
            
            # new_order_detail集合索引
            self.db.new_order_detail.create_index([("order_id", 1), ("book_id", 1)], unique=True)
            self.db.new_order_detail.create_index("order_id")
            
            # book集合索引（用于搜索功能）
            self.db.book.create_index("id", unique=True)
            # 创建全文索引用于搜索
            self.db.book.create_index([
                ("title", "text"),
                ("tags", "text"),
                ("content", "text"),
                ("book_intro", "text"),
                ("author", "text")
            ])
            self.db.book.create_index("title")
            self.db.book.create_index("author")
            self.db.book.create_index("tags")
            
            logging.info("MongoDB collections and indexes initialized successfully")
        except Exception as e:
            logging.error(f"Error initializing MongoDB: {e}")

    def get_db_conn(self):
        return self.db


database_instance: Store = None
# global variable for database sync
init_completed_event = threading.Event()

# 订单超时时间（秒），默认30分钟
ORDER_TIMEOUT = 30 * 60


def cancel_timeout_orders():
    """自动取消超时的待付款订单"""
    global database_instance
    if database_instance is None:
        return
    
    try:
        current_time = time.time()
        # 查找超时的待付款订单
        timeout_orders = database_instance.db.new_order.find({
            "status": "待付款",
            "create_time": {"$lt": current_time - ORDER_TIMEOUT}
        })
        
        from be.model.buyer import Buyer
        buyer = Buyer()
        
        for order in timeout_orders:
            order_id = order.get("order_id")
            user_id = order.get("user_id")
            logging.info(f"Auto canceling timeout order: {order_id}")
            # 取消订单（不退款，因为还没付款）
            database_instance.db.new_order.update_one(
                {"order_id": order_id},
                {"$set": {"status": "已取消", "cancel_time": current_time, "cancel_reason": "超时未付款"}}
            )
            # 恢复库存
            store_id = order.get("store_id")
            order_details = database_instance.db.new_order_detail.find({"order_id": order_id})
            for detail in order_details:
                book_id = detail.get("book_id")
                count = detail.get("count", 0)
                database_instance.db.store.update_one(
                    {"store_id": store_id, "book_id": book_id},
                    {"$inc": {"stock_level": count}}
                )
    except Exception as e:
        logging.error(f"Error canceling timeout orders: {e}")


def timeout_order_checker():
    """后台任务：定期检查并取消超时订单"""
    while True:
        try:
            time.sleep(60)  # 每分钟检查一次
            cancel_timeout_orders()
        except Exception as e:
            logging.error(f"Timeout order checker error: {e}")


def init_database(db_path):
    global database_instance
    database_instance = Store(db_path)
    
    # 启动后台任务检查超时订单
    timeout_thread = threading.Thread(target=timeout_order_checker, daemon=True)
    timeout_thread.start()
    
    # 迁移图书数据
    try:
        from be.model.migrate_data import migrate_book_data
        migrate_book_data()
    except Exception as e:
        logging.warning(f"Failed to migrate book data: {e}")


def get_db_conn():
    global database_instance
    return database_instance.get_db_conn()
